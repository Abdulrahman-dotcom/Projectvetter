import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.services.billing_store import get_billing_store
from tests.conftest import make_auth_headers
from tests.test_phase2_vetting import make_rich_docx


def _create_project(api: TestClient, headers: dict[str, str]) -> dict[str, object]:
    res = api.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Solar Microgrids for Small Businesses in Kano",
            "school": "Bayero University Kano",
            "department": "Electrical Engineering",
        },
    )
    assert res.status_code == 201
    return dict(res.json())


def test_launch_mode_fair_use_caps_and_existing_reports_stay_readable(api: TestClient) -> None:
    headers = make_auth_headers("launch-user", "launch@unilag.edu.ng")
    proj = _create_project(api, headers)
    chapters = proj["chapters"]
    assert isinstance(chapters, list)
    ch1_id = chapters[0]["id"]

    # Default launch cap is 3 vetting runs per chapter per day.
    for i in range(3):
        up = api.post(
            f"/api/v1/chapters/{ch1_id}/versions",
            headers=headers,
            files={"file": (f"v{i}.docx", make_rich_docx(), "application/octet-stream")},
        )
        assert up.status_code == 201

    # 4th run on the same chapter today hits 429 with friendly message + resets_at.
    blocked = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers,
        files={"file": ("v4.docx", make_rich_docx(), "application/octet-stream")},
    )
    assert blocked.status_code == 429
    detail = blocked.json()["detail"]
    assert detail["code"] == "fair_use_cap_reached"
    assert detail["limit"] == 3
    assert detail["resets_at"] is not None

    # Existing work is NEVER locked when a limit is hit.
    assert api.get(f"/api/v1/chapters/{ch1_id}/report", headers=headers).status_code == 200


def test_paid_mode_starter_limit_founding_discount_instalments_and_codes(api: TestClient) -> None:
    billing = get_billing_store()
    billing.config.payments_enabled = True
    billing.config.free_period_ends_at = datetime.now(UTC) - timedelta(days=1)

    headers = make_auth_headers("paid-user", "ada@unilag.edu.ng")
    proj = _create_project(api, headers)
    chapters = proj["chapters"]
    assert isinstance(chapters, list)
    ch1_id = chapters[0]["id"]
    ch2_id = chapters[1]["id"]

    # Starter allows 1 vet run total.
    assert (
        api.post(
            f"/api/v1/chapters/{ch1_id}/versions",
            headers=headers,
            files={"file": ("v1.docx", make_rich_docx(), "application/octet-stream")},
        ).status_code
        == 201
    )

    # 2nd vet run hits 402 with upgrade options.
    blocked = api.post(
        f"/api/v1/chapters/{ch2_id}/versions",
        headers=headers,
        files={"file": ("ch2.docx", make_rich_docx(), "application/octet-stream")},
    )
    assert blocked.status_code == 402
    assert "project_pass" in blocked.json()["detail"]["upgrade_options"]

    # Validate promo/group code and block self-referral.
    ent = api.get("/api/v1/me/entitlements", headers=headers).json()
    assert ent["founding_discount_available"] is True
    own_ref = ent["referral_code"]

    self_ref = api.post("/api/v1/codes/validate", headers=headers, json={"code": own_ref}).json()
    assert self_ref["valid"] is False

    dept = api.post("/api/v1/codes/validate", headers=headers, json={"code": "DEPT25"}).json()
    assert dept["valid"] is True
    assert dept["kind"] == "group"
    assert dept["discount_pct"] == 25

    # Project Pass (₦7,500) + DEPT25 (25%) + Founding Student (20%) = 45% off, 2 instalments.
    checkout = api.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "plan_code": "project_pass",
            "promo_code": "DEPT25",
            "use_instalments": True,
        },
    )
    assert checkout.status_code == 201
    co = checkout.json()
    assert co["founding_discount_applied"] is True
    assert co["total_instalments"] == 2
    # 750_000 * 0.55 = 412_500 net; 1st instalment = 206_250 kobo.
    assert co["amount_kobo"] == 206_250

    # Verify payment activates Project Pass.
    verified = api.get(f"/api/v1/payments/{co['reference']}/verify", headers=headers)
    assert verified.status_code == 200
    assert verified.json()["entitlement_activated"] is True

    # Chapter 2 upload now succeeds!
    assert (
        api.post(
            f"/api/v1/chapters/{ch2_id}/versions",
            headers=headers,
            files={"file": ("ch2.docx", make_rich_docx(), "application/octet-stream")},
        ).status_code
        == 201
    )

    # Founding discount is no longer available on a second purchase.
    ent_after = api.get("/api/v1/me/entitlements", headers=headers).json()
    assert ent_after["founding_discount_available"] is False


def test_paystack_webhook_signature_and_idempotency(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "sk_test_webhook_secret_key"  # noqa: S105
    monkeypatch.setenv("PAYSTACK_SECRET_KEY", secret)
    get_settings.cache_clear()

    billing = get_billing_store()
    billing.config.payments_enabled = True
    billing.config.free_period_ends_at = datetime.now(UTC) - timedelta(days=1)

    headers = make_auth_headers("hook-user", "hook@unilag.edu.ng")
    # Create payment record directly via billing store to avoid outbound Paystack HTTP call.
    from app.services.billing_store import PaymentRecord

    billing.save_payment(
        PaymentRecord(
            id="pay-1",
            user_id="hook-user",
            plan_code="project_pass",
            chapter_id=None,
            reference="PV-HOOKTEST01",
            amount_kobo=750_000,
            original_amount_kobo=750_000,
            discount_kobo=0,
        )
    )

    body = json.dumps({"event": "charge.success", "data": {"reference": "PV-HOOKTEST01"}}).encode(
        "utf-8"
    )

    # Bad signature rejected with 401.
    bad = api.post(
        "/api/v1/payments/paystack/webhook",
        content=body,
        headers={"x-paystack-signature": "invalid"},
    )
    assert bad.status_code == 401

    # Valid HMAC-SHA512 signature activates entitlement idempotently.
    sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha512).hexdigest()
    ok1 = api.post(
        "/api/v1/payments/paystack/webhook",
        content=body,
        headers={"x-paystack-signature": sig},
    )
    assert ok1.status_code == 200
    ok2 = api.post(
        "/api/v1/payments/paystack/webhook",
        content=body,
        headers={"x-paystack-signature": sig},
    )
    assert ok2.status_code == 200

    # Exactly one entitlement granted despite duplicate webhook.
    assert len(billing.list_user_entitlements("hook-user")) == 1
    ent = api.get("/api/v1/me/entitlements", headers=headers).json()
    assert ent["active_plan_code"] == "project_pass"
