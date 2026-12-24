from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

EntitlementAction = Literal["vet_run", "reupload", "coach_message", "export"]
PlanScope = Literal["account", "chapter", "project"]
CodeKind = Literal["referral", "promo", "group"]
PaymentStatus = Literal["pending", "success", "failed"]


class PlanLimitItem(BaseModel):
    action: EntitlementAction
    limit_value: int | None = None
    period: Literal["day", "lifetime", "none"]
    scope: Literal["per_chapter", "per_account"]
    detail_level: Literal["full", "limited"] = "full"


class PlanResponse(BaseModel):
    id: str
    code: str
    name: str
    description: str
    price_kobo: int = Field(ge=0)
    price_ngn: int = Field(ge=0)
    per_chapter_ngn: int | None = None
    scope: PlanScope
    is_highlighted: bool = False
    allows_instalments: bool = False
    features: list[str] = Field(default_factory=list)
    limits: list[PlanLimitItem] = Field(default_factory=list)


class EntitlementDecision(BaseModel):
    allowed: bool
    code: str
    message: str
    limit: int | None = None
    used: int = 0
    resets_at: datetime | None = None
    detail_level: Literal["full", "limited"] = "full"
    in_launch_mode: bool = True
    upgrade_options: list[str] = Field(default_factory=list)


class UserEntitlementsResponse(BaseModel):
    in_launch_mode: bool
    payments_enabled: bool
    free_period_ends_at: datetime | None = None
    active_plan_code: str
    active_plan_name: str
    is_founding_student: bool
    founding_discount_available: bool
    founding_discount_pct: int = 20
    referral_code: str | None = None
    vet_runs_limit_per_chapter_day: int | None = None
    coach_messages_used_today: int = 0
    coach_messages_limit_day: int | None = None
    exports_used: int = 0
    exports_limit: int | None = None


class CodeValidateRequest(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    plan_code: str = "project_pass"


class CodeValidateResponse(BaseModel):
    valid: bool
    code: str
    kind: CodeKind | None = None
    discount_pct: int = 0
    discount_kobo: int = 0
    message: str


class CheckoutRequest(BaseModel):
    plan_code: str
    chapter_id: str | None = None
    promo_code: str | None = None
    use_instalments: bool = False


class CheckoutResponse(BaseModel):
    reference: str
    authorization_url: str
    amount_kobo: int
    original_amount_kobo: int
    discount_kobo: int
    founding_discount_applied: bool = False
    applied_code: str | None = None
    instalment_no: int = 1
    total_instalments: int = 1
    status: PaymentStatus = "pending"


class PaymentVerifyResponse(BaseModel):
    reference: str
    status: PaymentStatus
    plan_code: str
    entitlement_activated: bool
    message: str
