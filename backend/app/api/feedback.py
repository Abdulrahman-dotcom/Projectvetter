"""In-app student feedback endpoint (owner-readable only via Supabase RLS)."""

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.services.rate_limit import coach_rate_limiter

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackCreate(BaseModel):
    page: str = Field(default="/", min_length=1, max_length=160)
    message: str = Field(..., min_length=3, max_length=2000)


class FeedbackResponse(BaseModel):
    received: bool = True
    detail: str = "Thank you! Your feedback has been sent."


@router.post("", response_model=FeedbackResponse, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    body: FeedbackCreate,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> FeedbackResponse:
    coach_rate_limiter.check(f"feedback:{user.user_id}")
    clean_page = body.page.strip()[:160] or "/"
    clean_message = body.message.strip()
    await store.create_feedback(user, clean_page, clean_message)
    return FeedbackResponse()
