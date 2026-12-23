from fastapi import APIRouter, Depends

from app.db.repository import DataStore, get_data_store
from app.schemas.config import PublicConfigResponse

router = APIRouter(tags=["config"])


@router.get("/config/public", response_model=PublicConfigResponse)
async def public_config(
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> PublicConfigResponse:
    return await store.get_public_config()
