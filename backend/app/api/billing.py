import json
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.auth.jwt import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.db.repository import DataStore, get_data_store
from app.schemas.billing import (
    CheckoutRequest,
    CheckoutResponse,
    CodeValidateRequest,
    CodeValidateResponse,
    PaymentVerifyResponse,
    PlanResponse,
    UserEntitlementsResponse,
)
from app.services.billing_store import BillingStore, PaymentRecord, get_billing_store
from app.services.entitlements import build_user_entitlements_summary
from app.services.payments.paystack import PaystackClient, verify_webhook_signature

router = APIRouter(tags=["billing"])


def _validate_code_for_user(
    *,
    raw_code: str,
    user_id: str,
    billing: BillingStore,
) -> CodeValidateResponse:
    clean = raw_code.strip().upper()
    rec = billing.get_code(clean)
    if rec is None or not rec.active:
        return CodeValidateResponse(
            valid=False, code=clean, message="That code is not valid. Please check and try again."
        )
    if rec.expires_at and rec.expires_at < datetime.now(UTC):
        return CodeValidateResponse(valid=False, code=clean, message="This code has expired.")
    if rec.max_uses is not None and rec.uses_count >= rec.max_uses:
        return CodeValidateResponse(
            valid=False, code=clean, message="This code has reached its maximum number of uses."
        )
    if rec.owner_user_id and rec.owner_user_id == user_id:
        return CodeValidateResponse(
            valid=False, code=clean, message="You cannot apply your own referral code."
        )
    if billing.has_redeemed(clean, user_id):
        return CodeValidateResponse(
            valid=False, code=clean, message="You have already used this code."
        )
    kind_label = {
        "referral": "Referral discount",
        "promo": "Promo code",
        "group": "Department/group bundle discount",
    }[rec.kind]
    return CodeValidateResponse(
        valid=True,
        code=rec.code,
        kind=rec.kind,
        discount_pct=rec.discount_pct,
        discount_kobo=rec.discount_kobo,
        message=f"{kind_label} applied ({rec.discount_pct}% off).",
    )


def _activate_payment(payment: PaymentRecord, billing: BillingStore) -> bool:
    if payment.status == "success":
        return False  # Idempotent: already processed.
    payment.status = "success"
    billing.grant_entitlement(
        user_id=payment.user_id,
        plan_code=payment.plan_code,
        chapter_id=payment.chapter_id,
        source="payment",
    )
    if payment.applied_code:
        code_rec = billing.get_code(payment.applied_code)
        billing.record_redemption(payment.applied_code, payment.user_id)
        if code_rec and code_rec.kind == "referral" and code_rec.owner_user_id:
            # Reward referrer with a Chapter Pass bonus.
            billing.grant_entitlement(
                user_id=code_rec.owner_user_id,
                plan_code="chapter_pass",
                source="referral",
            )
    return True


@router.get("/me/entitlements", response_model=UserEntitlementsResponse)
async def get_my_entitlements(
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
) -> UserEntitlementsResponse:
    profile = await store.get_profile(user)
    if profile.referral_code:
        billing.register_referral_code(user.user_id, profile.referral_code)
    return build_user_entitlements_summary(user=user, profile=profile, billing=billing)


@router.get("/plans", response_model=list[PlanResponse])
async def list_plans(
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
) -> list[PlanResponse]:
    return billing.list_plans()


@router.post("/codes/validate", response_model=CodeValidateResponse)
async def validate_code(
    body: CodeValidateRequest,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
) -> CodeValidateResponse:
    return _validate_code_for_user(raw_code=body.code, user_id=user.user_id, billing=billing)


@router.post("/checkout", response_model=CheckoutResponse, status_code=status.HTTP_201_CREATED)
async def create_checkout(
    body: CheckoutRequest,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> CheckoutResponse:
    plan = billing.get_plan(body.plan_code)
    if plan is None or plan.price_kobo <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select a valid paid plan.",
        )
    if plan.scope == "chapter" and not body.chapter_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please select which chapter this Chapter Pass is for.",
        )
    if body.use_instalments and not plan.allows_instalments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{plan.name} does not support instalment payments.",
        )

    profile = await store.get_profile(user)
    original_kobo = plan.price_kobo
    total_pct = 0
    flat_kobo = 0
    applied_code: str | None = None
    founding_applied = False

    if body.promo_code:
        check = _validate_code_for_user(
            raw_code=body.promo_code, user_id=user.user_id, billing=billing
        )
        if not check.valid:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=check.message)
        total_pct += check.discount_pct
        flat_kobo += check.discount_kobo
        applied_code = check.code

    # Founding Student automatic discount on first paid purchase after launch mode ends.
    if profile.is_founding_student and not billing.has_used_founding_discount(user.user_id):
        total_pct += billing.config.founding_student_discount_pct
        founding_applied = True

    capped_pct = min(60, total_pct)
    discount_kobo = min(original_kobo, round(original_kobo * capped_pct / 100) + flat_kobo)
    net_kobo = max(10_000, original_kobo - discount_kobo)  # Minimum ₦100 for Paystack.

    total_instalments = 2 if body.use_instalments else 1
    charge_kobo = round(net_kobo / 2) if body.use_instalments else net_kobo
    reference = f"PV-{uuid.uuid4().hex[:14].upper()}"
    order_id = str(uuid.uuid4())

    paystack = PaystackClient(settings)
    init = await paystack.initialize_transaction(
        email=user.email or f"{user.user_id}@projectvetter.local",
        amount_kobo=charge_kobo,
        reference=reference,
        metadata={
            "user_id": user.user_id,
            "plan_code": plan.code,
            "order_id": order_id,
        },
    )

    payment = PaymentRecord(
        id=str(uuid.uuid4()),
        user_id=user.user_id,
        plan_code=plan.code,
        chapter_id=body.chapter_id,
        reference=init.reference,
        amount_kobo=charge_kobo,
        original_amount_kobo=original_kobo,
        discount_kobo=discount_kobo,
        status="pending",
        instalment_no=1,
        total_instalments=total_instalments,
        order_id=order_id,
        applied_code=applied_code,
        founding_discount_applied=founding_applied,
    )
    billing.save_payment(payment)

    return CheckoutResponse(
        reference=init.reference,
        authorization_url=init.authorization_url,
        amount_kobo=charge_kobo,
        original_amount_kobo=original_kobo,
        discount_kobo=discount_kobo,
        founding_discount_applied=founding_applied,
        applied_code=applied_code,
        instalment_no=1,
        total_instalments=total_instalments,
        status="pending",
    )


@router.get("/payments/{reference}/verify", response_model=PaymentVerifyResponse)
async def verify_payment(
    reference: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> PaymentVerifyResponse:
    payment = billing.get_payment(reference)
    if payment is None or payment.user_id != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found.")

    if payment.status == "success":
        return PaymentVerifyResponse(
            reference=payment.reference,
            status="success",
            plan_code=payment.plan_code,
            entitlement_activated=True,
            message="Payment already confirmed. Your plan is active.",
        )

    paystack = PaystackClient(settings)
    ok = await paystack.verify_transaction(reference)
    if not ok:
        payment.status = "failed"
        return PaymentVerifyResponse(
            reference=payment.reference,
            status="failed",
            plan_code=payment.plan_code,
            entitlement_activated=False,
            message="Payment was not completed. No charges were applied.",
        )

    _activate_payment(payment, billing)
    return PaymentVerifyResponse(
        reference=payment.reference,
        status="success",
        plan_code=payment.plan_code,
        entitlement_activated=True,
        message="Payment confirmed! Your plan is now active.",
    )


@router.post("/payments/paystack/webhook", status_code=status.HTTP_200_OK)
async def paystack_webhook(
    request: Request,
    x_paystack_signature: str | None = Header(default=None),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, bool]:
    raw_body = await request.body()
    secret = settings.paystack_secret_key
    if not verify_webhook_signature(raw_body, x_paystack_signature, secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Paystack webhook signature.",
        )
    payload = json.loads(raw_body.decode("utf-8"))
    if payload.get("event") == "charge.success":
        ref = str((payload.get("data") or {}).get("reference", ""))
        payment = billing.get_payment(ref)
        if payment is not None:
            _activate_payment(payment, billing)
    return {"received": True}
