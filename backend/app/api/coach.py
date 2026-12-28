from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.llm.factory import get_llm_client
from app.schemas.coach import (
    CoachMessageCreate,
    CoachReplyResponse,
    CoachThreadResponse,
)
from app.services.billing_store import BillingStore, get_billing_store
from app.services.coach import build_suggested_prompts, generate_coach_reply
from app.services.entitlements import enforce_entitlement
from app.services.rate_limit import coach_rate_limiter

router = APIRouter(prefix="/coach", tags=["coach"])


@router.get("/threads/{chapter_id}", response_model=CoachThreadResponse)
async def get_coach_thread(
    chapter_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> CoachThreadResponse:
    coach_rate_limiter.check(f"coach:{user.user_id}")
    chapter = await store.get_chapter(user, chapter_id)
    report = await store.get_latest_report(user, chapter_id)
    messages = await store.list_coach_messages(user, chapter_id)
    return CoachThreadResponse(
        chapter_id=chapter.id,
        chapter_number=chapter.number,
        chapter_title=chapter.title,
        latest_score=report.overall_score if report else None,
        open_issues_count=len(report.issues) if report else 0,
        suggested_prompts=build_suggested_prompts(report),
        messages=messages,
    )


@router.post(
    "/threads/{chapter_id}/messages",
    response_model=CoachReplyResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_coach_message(
    chapter_id: str,
    body: CoachMessageCreate,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
) -> CoachReplyResponse:
    coach_rate_limiter.check(f"coach:{user.user_id}")
    chapter = await store.get_chapter(user, chapter_id)
    enforce_entitlement(user=user, action="coach_message", billing=billing, chapter_id=chapter_id)
    project = await store.get_current_project(user)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    report = await store.get_latest_report(user, chapter_id)
    history = await store.list_coach_messages(user, chapter_id)
    content = body.content.strip()

    user_msg = await store.add_coach_message(
        user=user,
        project_id=project.id,
        chapter_id=chapter.id,
        role="user",
        content=content,
    )
    reply = await generate_coach_reply(
        llm=get_llm_client(),
        project=project,
        chapter=chapter,
        report=report,
        history=history,
        user_message=content,
    )
    assistant_msg = await store.add_coach_message(
        user=user,
        project_id=project.id,
        chapter_id=chapter.id,
        role="assistant",
        content=reply.text,
        tokens=reply.tokens_out,
    )
    billing.record_usage(user.user_id, "coach_message", chapter_id=chapter.id)
    return CoachReplyResponse(user_message=user_msg, assistant_message=assistant_msg)
