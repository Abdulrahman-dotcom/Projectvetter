import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.services.billing_store import get_billing_store
from app.services.formatly_client import FormatlyClient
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


def test_readiness_locks_until_all_five_chapters_ready_and_enforces_flag_and_trial(
    api: TestClient,
) -> None:
    headers_a = make_auth_headers("submit-a", "a@unilag.edu.ng")
    headers_b = make_auth_headers("submit-b", "b@unilag.edu.ng")

    proj = _create_project(api, headers_a)
    proj_id = str(proj["id"])
    chapters = proj["chapters"]
    assert isinstance(chapters, list)

    # 1. Initially locked (0 of 5 ready), shortcut points to Chapter 1.
    r0 = api.get(f"/api/v1/projects/{proj_id}/readiness", headers=headers_a)
    assert r0.status_code == 200
    body0 = r0.json()
    assert body0["unlocked"] is False
    assert body0["ready_count"] == 0
    assert body0["formatting_enabled"] is False
    assert body0["next_unfinished_chapter"]["number"] == 1

    # Cross-user isolation: User B cannot read User A's readiness.
    assert api.get(f"/api/v1/projects/{proj_id}/readiness", headers=headers_b).status_code == 404

    # 2. Export fails with 503 while formatting_enabled is False.
    disabled = api.post(
        f"/api/v1/projects/{proj_id}/exports",
        headers=headers_a,
        json={"template": "general_academic"},
    )
    assert disabled.status_code == 503

    # 3. Turn flag on while chapters are still unfinished -> 409 Conflict (locked).
    billing = get_billing_store()
    billing.config.formatting_enabled = True
    locked = api.post(
        f"/api/v1/projects/{proj_id}/exports",
        headers=headers_a,
        json={"template": "general_academic"},
    )
    assert locked.status_code == 409

    # 4. Upload cited drafts for all 5 chapters so each reaches >= 75% (ready).
    rich = make_rich_docx(include_citations=True)
    for ch in chapters:
        up = api.post(
            f"/api/v1/chapters/{ch['id']}/versions",
            headers=headers_a,
            files={"file": (f"ch{ch['number']}.docx", rich, "application/octet-stream")},
        )
        assert up.status_code == 201

    r5 = api.get(f"/api/v1/projects/{proj_id}/readiness", headers=headers_a).json()
    assert r5["unlocked"] is True
    assert r5["ready_count"] == 5
    assert r5["next_unfinished_chapter"] is None

    # 5. First free formatted export succeeds (stubbed Formatly client).
    exp1 = api.post(
        f"/api/v1/projects/{proj_id}/exports",
        headers=headers_a,
        json={"template": "general_academic"},
    )
    assert exp1.status_code == 201
    exp_id = exp1.json()["id"]
    assert exp1.json()["status"] == "completed"
    assert exp1.json()["formatly_job_id"].startswith("fmt-stub-")

    # Owner can fetch export; User B gets 404.
    assert api.get(f"/api/v1/exports/{exp_id}", headers=headers_a).status_code == 200
    assert api.get(f"/api/v1/exports/{exp_id}", headers=headers_b).status_code == 404

    # 6. Second export hits the 1-free-export-per-account trial limit (402).
    exp2 = api.post(
        f"/api/v1/projects/{proj_id}/exports",
        headers=headers_a,
        json={"template": "general_academic"},
    )
    assert exp2.status_code == 402
    assert exp2.json()["detail"]["code"] == "export_trial_used"


@pytest.mark.anyio
async def test_formatly_client_http_contract_against_mock() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/api/jobs":
            return httpx.Response(
                201,
                json={"job_id": "fmt-real-123", "status": "queued"},
            )
        if request.method == "GET" and request.url.path == "/api/jobs/fmt-real-123":
            return httpx.Response(
                200,
                json={
                    "job_id": "fmt-real-123",
                    "status": "completed",
                    "download_url": "https://formatly.example/api/jobs/fmt-real-123/download/pdf",
                },
            )
        return httpx.Response(404)

    settings = Settings(formatly_api_url="https://formatly.example")
    client = FormatlyClient(settings, transport=httpx.MockTransport(handler))
    submitted = await client.submit_job(
        project_id="proj-1", template="general_academic", merged_docx_bytes=b"docx"
    )
    assert submitted.job_id == "fmt-real-123"
    assert submitted.status == "queued"

    polled = await client.get_job("fmt-real-123")
    assert polled.status == "completed"
    assert polled.download_url and polled.download_url.endswith("/download/pdf")
