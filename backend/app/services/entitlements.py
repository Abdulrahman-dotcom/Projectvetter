"""Single centralised entitlements service: `can_user_do(user, action)`.

Never scatter plan or fair-use checks across routes. All action gates call
`enforce_entitlement(...)`, which delegates here and returns friendly, specific
limit messages (what limit, when it resets, and how to upgrade or wait).

Existing work (viewing/downloading reports and versions) is NEVER gated.
"""

from datetime import UTC, datetime

from fastapi import HTTPException, status

from app.auth.jwt import CurrentUser
from app.schemas.billing import (
    EntitlementAction,
    EntitlementDecision,
    PlanLimitItem,
    PlanResponse,
    UserEntitlementsResponse,
)
from app.schemas.profile import ProfileResponse
from app.services.billing_store import BillingStore

_PLAN_RANK = {"starter": 0, "chapter_pass": 1, "project_pass": 2, "priority": 3}


def _resolve_plan_for_user(
    billing: BillingStore,
    user_id: str,
    chapter_id: str | None,
    now: datetime,
) -> PlanResponse:
    entitlements = billing.list_user_entitlements(user_id, now=now)
    best_code = "starter"
    for ent in entitlements:
        if ent.plan_code == "chapter_pass" and chapter_id and ent.chapter_id != chapter_id:
            continue
        if _PLAN_RANK.get(ent.plan_code, 0) > _PLAN_RANK.get(best_code, 0):
            best_code = ent.plan_code
    plan = billing.get_plan(best_code)
    assert plan is not None
    return plan


def _find_limit(plan: PlanResponse, action: EntitlementAction) -> PlanLimitItem | None:
    for item in plan.limits:
        if item.action == action:
            return item
    return None


def can_user_do(
    *,
    user: CurrentUser,
    action: EntitlementAction,
    billing: BillingStore,
    chapter_id: str | None = None,
    now: datetime | None = None,
) -> EntitlementDecision:
    current = now or datetime.now(UTC)
    cfg = billing.config
    in_launch = cfg.in_launch_mode(current)

    # 1. Launch mode (or payments disabled): full access within configurable fair-use caps.
    if in_launch:
        if action in ("vet_run", "reupload"):
            cap = cfg.launch_vet_runs_per_chapter_per_day
            used, resets_at = billing.count_usage(
                user_id=user.user_id,
                action="vet_run",
                period="day",
                chapter_id=chapter_id,
                now=current,
            )
            if used >= cap:
                return EntitlementDecision(
                    allowed=False,
                    code="fair_use_cap_reached",
                    message=(
                        f"You've reached today's fair-use cap of {cap} reviews for this chapter. "
                        "Your daily allowance resets at midnight UTC — take time to refine your "
                        "draft in Word and come back then."
                    ),
                    limit=cap,
                    used=used,
                    resets_at=resets_at,
                    detail_level="full",
                    in_launch_mode=True,
                )
            return EntitlementDecision(
                allowed=True,
                code="launch_access",
                message="Included free during launch.",
                limit=cap,
                used=used,
                resets_at=resets_at,
                detail_level="full",
                in_launch_mode=True,
            )

        if action == "coach_message":
            cap = cfg.launch_coach_messages_per_day
            used, resets_at = billing.count_usage(
                user_id=user.user_id,
                action="coach_message",
                period="day",
                now=current,
            )
            if used >= cap:
                return EntitlementDecision(
                    allowed=False,
                    code="fair_use_cap_reached",
                    message=(
                        f"You've used all {cap} Dr. AI messages for today. "
                        "Your daily limit resets at midnight UTC."
                    ),
                    limit=cap,
                    used=used,
                    resets_at=resets_at,
                    detail_level="full",
                    in_launch_mode=True,
                )
            return EntitlementDecision(
                allowed=True,
                code="launch_access",
                message="Included free during launch.",
                limit=cap,
                used=used,
                resets_at=resets_at,
                detail_level="full",
                in_launch_mode=True,
            )

        # Formatted export: 1 free trial export per account even during launch.
        cap = cfg.launch_exports_per_account
        used, _ = billing.count_usage(
            user_id=user.user_id, action="export", period="lifetime", now=current
        )
        if used >= cap:
            return EntitlementDecision(
                allowed=False,
                code="export_trial_used",
                message=(
                    f"You've used your {cap} free formatted export. "
                    "You can still download your earlier export anytime."
                ),
                limit=cap,
                used=used,
                detail_level="full",
                in_launch_mode=True,
            )
        return EntitlementDecision(
            allowed=True,
            code="launch_export_trial",
            message="1 free formatted export included.",
            limit=cap,
            used=used,
            detail_level="full",
            in_launch_mode=True,
        )

    # 2. Paid mode: resolve active plan & check plan_limits.
    plan = _resolve_plan_for_user(billing, user.user_id, chapter_id, current)
    mapped_action: EntitlementAction = "vet_run" if action == "reupload" else action
    limit_item = _find_limit(plan, mapped_action)

    if limit_item is None or limit_item.limit_value is None:
        return EntitlementDecision(
            allowed=True,
            code="plan_unlimited",
            message=f"Included in your {plan.name}.",
            detail_level=limit_item.detail_level if limit_item else "full",
            in_launch_mode=False,
        )

    scope_chapter = chapter_id if limit_item.scope == "per_chapter" else None
    used, resets_at = billing.count_usage(
        user_id=user.user_id,
        action=mapped_action,
        period=limit_item.period,
        chapter_id=scope_chapter,
        now=current,
    )
    if used >= limit_item.limit_value:
        upgrade_options = (
            ["chapter_pass", "project_pass", "priority"]
            if plan.code == "starter"
            else ["project_pass", "priority"]
            if plan.code == "chapter_pass"
            else ["priority"]
        )
        reset_hint = (
            " It resets at midnight UTC, or you can upgrade for higher limits."
            if limit_item.period == "day"
            else " Upgrade to Chapter Pass or Project Pass to continue."
        )
        return EntitlementDecision(
            allowed=False,
            code="plan_limit_reached",
            message=(
                f"You've reached your {plan.name} limit ({used}/{limit_item.limit_value})."
                f"{reset_hint}"
            ),
            limit=limit_item.limit_value,
            used=used,
            resets_at=resets_at,
            detail_level=limit_item.detail_level,
            in_launch_mode=False,
            upgrade_options=upgrade_options,
        )

    return EntitlementDecision(
        allowed=True,
        code="plan_allowed",
        message=f"Included in your {plan.name}.",
        limit=limit_item.limit_value,
        used=used,
        resets_at=resets_at,
        detail_level=limit_item.detail_level,
        in_launch_mode=False,
    )


def enforce_entitlement(
    *,
    user: CurrentUser,
    action: EntitlementAction,
    billing: BillingStore,
    chapter_id: str | None = None,
) -> EntitlementDecision:
    decision = can_user_do(
        user=user,
        action=action,
        billing=billing,
        chapter_id=chapter_id,
    )
    if not decision.allowed:
        http_status = (
            status.HTTP_429_TOO_MANY_REQUESTS
            if decision.code == "fair_use_cap_reached"
            else status.HTTP_402_PAYMENT_REQUIRED
        )
        raise HTTPException(
            status_code=http_status,
            detail={
                "code": decision.code,
                "message": decision.message,
                "limit": decision.limit,
                "used": decision.used,
                "resets_at": decision.resets_at.isoformat() if decision.resets_at else None,
                "upgrade_options": decision.upgrade_options,
            },
        )
    return decision


def build_user_entitlements_summary(
    *,
    user: CurrentUser,
    profile: ProfileResponse,
    billing: BillingStore,
    now: datetime | None = None,
) -> UserEntitlementsResponse:
    current = now or datetime.now(UTC)
    cfg = billing.config
    in_launch = cfg.in_launch_mode(current)
    plan = _resolve_plan_for_user(billing, user.user_id, None, current)

    coach_used, _ = billing.count_usage(
        user_id=user.user_id, action="coach_message", period="day", now=current
    )
    exports_used, _ = billing.count_usage(
        user_id=user.user_id, action="export", period="lifetime", now=current
    )

    if in_launch:
        vet_limit: int | None = cfg.launch_vet_runs_per_chapter_per_day
        coach_limit: int | None = cfg.launch_coach_messages_per_day
        export_limit: int | None = cfg.launch_exports_per_account
    else:
        vl = _find_limit(plan, "vet_run")
        cl = _find_limit(plan, "coach_message")
        el = _find_limit(plan, "export")
        vet_limit = vl.limit_value if vl else None
        coach_limit = cl.limit_value if cl else None
        export_limit = el.limit_value if el else None

    founding_available = profile.is_founding_student and not billing.has_used_founding_discount(
        user.user_id
    )
    return UserEntitlementsResponse(
        in_launch_mode=in_launch,
        payments_enabled=cfg.payments_enabled,
        free_period_ends_at=cfg.free_period_ends_at,
        active_plan_code="launch_free" if in_launch else plan.code,
        active_plan_name="Free Launch Access" if in_launch else plan.name,
        is_founding_student=profile.is_founding_student,
        founding_discount_available=founding_available,
        founding_discount_pct=cfg.founding_student_discount_pct,
        referral_code=profile.referral_code,
        vet_runs_limit_per_chapter_day=vet_limit,
        coach_messages_used_today=coach_used,
        coach_messages_limit_day=coach_limit,
        exports_used=exports_used,
        exports_limit=export_limit,
    )
