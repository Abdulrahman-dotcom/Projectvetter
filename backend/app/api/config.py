from fastapi import APIRouter, Depends

from app.db.repository import DataStore, get_data_store
from app.schemas.config import PublicConfigResponse
from app.services.billing_store import BillingStore, get_billing_store

router = APIRouter(tags=["config"])


@router.get("/config/public", response_model=PublicConfigResponse)
async def public_config(
    store: DataStore = Depends(get_data_store),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
) -> PublicConfigResponse:
    cfg = await store.get_public_config()
    return cfg.model_copy(
        update={
            "payments_enabled": billing.config.payments_enabled,
            "formatting_enabled": billing.config.formatting_enabled,
            "free_period_ends_at": billing.config.free_period_ends_at,
        }
    )
