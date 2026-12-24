"""Config-driven billing, plan, usage, and code store.

Holds the seeded defaults (matching `20261224000004_phase4_billing.sql`) so all
pricing, limits, and launch-mode flags are data-driven and mutable without a
redeploy.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.schemas.billing import (
    CodeKind,
    EntitlementAction,
    PaymentStatus,
    PlanLimitItem,
    PlanResponse,
)


@dataclass
class BillingConfig:
    payments_enabled: bool = False
    formatting_enabled: bool = False
    free_period_ends_at: datetime | None = None
    launch_vet_runs_per_chapter_per_day: int = 3
    launch_coach_messages_per_day: int = 30
    launch_exports_per_account: int = 1
    founding_student_discount_pct: int = 20

    def in_launch_mode(self, now: datetime | None = None) -> bool:
        current = now or datetime.now(UTC)
        if not self.payments_enabled:
            return True
        if self.free_period_ends_at is not None and current < self.free_period_ends_at:
            return True
        return False


@dataclass
class EntitlementRecord:
    id: str
    user_id: str
    plan_code: str
    chapter_id: str | None = None
    status: str = "active"
    source: str = "payment"
    starts_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    expires_at: datetime | None = None


@dataclass
class UsageEventRecord:
    user_id: str
    action: EntitlementAction
    chapter_id: str | None
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class PaymentRecord:
    id: str
    user_id: str
    plan_code: str
    chapter_id: str | None
    reference: str
    amount_kobo: int
    original_amount_kobo: int
    discount_kobo: int
    status: PaymentStatus = "pending"
    instalment_no: int = 1
    total_instalments: int = 1
    order_id: str = ""
    applied_code: str | None = None
    founding_discount_applied: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class CodeRecord:
    id: str
    code: str
    kind: CodeKind
    discount_pct: int = 0
    discount_kobo: int = 0
    max_uses: int | None = None
    uses_count: int = 0
    expires_at: datetime | None = None
    owner_user_id: str | None = None
    active: bool = True


def _default_plans() -> list[PlanResponse]:
    return [
        PlanResponse(
            id="plan-starter",
            code="starter",
            name="Starter (Free)",
            description="Try Dr. AI on one chapter and get 1 free formatted export.",
            price_kobo=0,
            price_ngn=0,
            per_chapter_ngn=None,
            scope="account",
            is_highlighted=False,
            allows_instalments=False,
            features=[
                "Vet 1 chapter (score + top issues)",
                "1 free formatted export",
                "Always keep your existing reports",
            ],
            limits=[
                PlanLimitItem(
                    action="vet_run",
                    limit_value=1,
                    period="lifetime",
                    scope="per_account",
                    detail_level="limited",
                ),
                PlanLimitItem(
                    action="coach_message",
                    limit_value=5,
                    period="lifetime",
                    scope="per_account",
                ),
                PlanLimitItem(
                    action="export",
                    limit_value=1,
                    period="lifetime",
                    scope="per_account",
                ),
            ],
        ),
        PlanResponse(
            id="plan-chapter",
            code="chapter_pass",
            name="Chapter Pass",
            description="Full feedback and unlimited re-uploads for a single chapter.",
            price_kobo=200_000,
            price_ngn=2_000,
            per_chapter_ngn=2_000,
            scope="chapter",
            is_highlighted=False,
            allows_instalments=False,
            features=[
                "Full rubric & issue breakdown for 1 chapter",
                "Unlimited re-uploads & version comparison",
                "Dr. AI coach chat for that chapter",
            ],
            limits=[
                PlanLimitItem(
                    action="vet_run",
                    limit_value=None,
                    period="none",
                    scope="per_chapter",
                ),
                PlanLimitItem(
                    action="coach_message",
                    limit_value=50,
                    period="day",
                    scope="per_account",
                ),
                PlanLimitItem(
                    action="export",
                    limit_value=1,
                    period="lifetime",
                    scope="per_account",
                ),
            ],
        ),
        PlanResponse(
            id="plan-project",
            code="project_pass",
            name="Project Pass",
            description="Everything you need from Chapter 1 to Final Submission.",
            price_kobo=750_000,
            price_ngn=7_500,
            per_chapter_ngn=1_500,
            scope="project",
            is_highlighted=True,
            allows_instalments=True,
            features=[
                "All 5 chapters (₦1,500/chapter vs ₦2,000)",
                "Unlimited re-uploads & version comparisons",
                "Dr. AI coach chat across all chapters",
                "Final Submission & 1 formatted export",
                "Optional 2-instalment payment",
            ],
            limits=[
                PlanLimitItem(
                    action="vet_run",
                    limit_value=None,
                    period="none",
                    scope="per_chapter",
                ),
                PlanLimitItem(
                    action="coach_message",
                    limit_value=100,
                    period="day",
                    scope="per_account",
                ),
                PlanLimitItem(
                    action="export",
                    limit_value=1,
                    period="lifetime",
                    scope="per_account",
                ),
            ],
        ),
        PlanResponse(
            id="plan-priority",
            code="priority",
            name="Priority Pass",
            description="Faster reviews, multiple formatted exports, and extended Dr. AI access.",
            price_kobo=1_350_000,
            price_ngn=13_500,
            per_chapter_ngn=2_700,
            scope="project",
            is_highlighted=False,
            allows_instalments=True,
            features=[
                "Everything in Project Pass",
                "Priority queue processing",
                "Up to 5 formatted exports",
                "Extended Dr. AI coach access",
                "Optional 2-instalment payment",
            ],
            limits=[
                PlanLimitItem(
                    action="vet_run",
                    limit_value=None,
                    period="none",
                    scope="per_chapter",
                ),
                PlanLimitItem(
                    action="coach_message",
                    limit_value=None,
                    period="none",
                    scope="per_account",
                ),
                PlanLimitItem(
                    action="export",
                    limit_value=5,
                    period="lifetime",
                    scope="per_account",
                ),
            ],
        ),
    ]


class BillingStore:
    def __init__(self) -> None:
        self.config = BillingConfig()
        self._plans: dict[str, PlanResponse] = {p.code: p for p in _default_plans()}
        self._entitlements: list[EntitlementRecord] = []
        self._usage: list[UsageEventRecord] = []
        self._payments: dict[str, PaymentRecord] = {}
        self._codes: dict[str, CodeRecord] = {
            "LAUNCH10": CodeRecord(
                id="code-launch10",
                code="LAUNCH10",
                kind="promo",
                discount_pct=10,
            ),
            "DEPT25": CodeRecord(
                id="code-dept25",
                code="DEPT25",
                kind="group",
                discount_pct=25,
                max_uses=50,
            ),
        }
        self._redemptions: set[tuple[str, str]] = set()  # (code, user_id)

    def list_plans(self) -> list[PlanResponse]:
        return list(self._plans.values())

    def get_plan(self, code: str) -> PlanResponse | None:
        return self._plans.get(code)

    def register_referral_code(self, user_id: str, code: str) -> None:
        upper = code.strip().upper()
        if upper and upper not in self._codes:
            self._codes[upper] = CodeRecord(
                id=f"ref-{user_id}",
                code=upper,
                kind="referral",
                discount_pct=10,
                owner_user_id=user_id,
            )

    def get_code(self, raw_code: str) -> CodeRecord | None:
        return self._codes.get(raw_code.strip().upper())

    def has_redeemed(self, code: str, user_id: str) -> bool:
        return (code.strip().upper(), user_id) in self._redemptions

    def record_redemption(self, code: str, user_id: str) -> None:
        rec = self.get_code(code)
        if rec and not self.has_redeemed(rec.code, user_id):
            self._redemptions.add((rec.code, user_id))
            rec.uses_count += 1

    def list_user_entitlements(
        self, user_id: str, now: datetime | None = None
    ) -> list[EntitlementRecord]:
        current = now or datetime.now(UTC)
        return [
            e
            for e in self._entitlements
            if e.user_id == user_id
            and e.status == "active"
            and (e.expires_at is None or e.expires_at > current)
        ]

    def grant_entitlement(
        self,
        *,
        user_id: str,
        plan_code: str,
        chapter_id: str | None = None,
        source: str = "payment",
    ) -> EntitlementRecord:
        rec = EntitlementRecord(
            id=str(uuid.uuid4()),
            user_id=user_id,
            plan_code=plan_code,
            chapter_id=chapter_id,
            source=source,
        )
        self._entitlements.append(rec)
        return rec

    def has_used_founding_discount(self, user_id: str) -> bool:
        return any(
            p.user_id == user_id and p.status == "success" and p.founding_discount_applied
            for p in self._payments.values()
        )

    def record_usage(
        self, user_id: str, action: EntitlementAction, chapter_id: str | None = None
    ) -> None:
        self._usage.append(
            UsageEventRecord(
                user_id=user_id,
                action=action,
                chapter_id=chapter_id,
                occurred_at=datetime.now(UTC),
            )
        )

    def count_usage(
        self,
        *,
        user_id: str,
        action: EntitlementAction,
        period: str,
        chapter_id: str | None = None,
        now: datetime | None = None,
    ) -> tuple[int, datetime | None]:
        current = now or datetime.now(UTC)
        resets_at: datetime | None = None
        if period == "day":
            start = current.replace(hour=0, minute=0, second=0, microsecond=0)
            resets_at = start + timedelta(days=1)
        else:
            start = datetime.min.replace(tzinfo=UTC)

        count = sum(
            1
            for ev in self._usage
            if ev.user_id == user_id
            and ev.action == action
            and ev.occurred_at >= start
            and (chapter_id is None or ev.chapter_id == chapter_id)
        )
        return count, resets_at

    def save_payment(self, payment: PaymentRecord) -> None:
        self._payments[payment.reference] = payment

    def get_payment(self, reference: str) -> PaymentRecord | None:
        return self._payments.get(reference)


_billing_store = BillingStore()


def get_billing_store() -> BillingStore:
    return _billing_store


def reset_billing_store() -> None:
    global _billing_store
    _billing_store = BillingStore()
