"""Authenticated endpoints for chapter-grounded likely defense panel questions."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.llm.base import LLMClient
from app.llm.factory import get_llm_client
from app.schemas.panel_questions import PanelQuestionsResponse
from app.services.panel_questions import (
    PANEL_QUESTIONS_DAILY_LIMIT,
    build_chapter_excerpts,
    compute_chapters_fingerprint,
    generate_panel_questions_from_chapters,
)
from app.services.rate_limit import export_rate_limiter

router = APIRouter(tags=["panel-questions"])


@router.get(
    "/projects/{project_id}/panel-questions",
    response_model=PanelQuestionsResponse,
)
async def get_panel_questions(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> PanelQuestionsResponse:
    """Return cached chapter-grounded panel questions for the current chapter versions.

    Never calls the LLM on page load.
    """
    project = await store.get_current_project(user)
    if project is None or project.id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    fp = compute_chapters_fingerprint(project)
    used_today = await store.count_panel_question_generations_today(user)
    cached = await store.get_cached_panel_questions(user, project_id, fp)
    if cached is not None:
        questions, model, created_at = cached
        return PanelQuestionsResponse(
            project_id=project_id,
            chapters_fingerprint=fp,
            status="ready",
            cached=True,
            model=model,
            daily_limit=PANEL_QUESTIONS_DAILY_LIMIT,
            generations_used_today=used_today,
            questions=questions,
            created_at=created_at,
        )

    return PanelQuestionsResponse(
        project_id=project_id,
        chapters_fingerprint=fp,
        status="not_generated",
        cached=False,
        daily_limit=PANEL_QUESTIONS_DAILY_LIMIT,
        generations_used_today=used_today,
        questions=[],
    )


@router.post(
    "/projects/{project_id}/panel-questions",
    response_model=PanelQuestionsResponse,
)
async def generate_panel_questions(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    llm: LLMClient = Depends(get_llm_client),  # noqa: B008
) -> PanelQuestionsResponse:
    """Generate ~15 chapter-grounded defense panel questions from uploaded chapter text.

    Results are cached in the database per (project_id, chapters_fingerprint).
    Server-side daily generation limits apply.
    """
    export_rate_limiter.check(f"panel-questions:{user.user_id}")
    project = await store.get_current_project(user)
    if project is None or project.id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    fp = compute_chapters_fingerprint(project)
    used_today = await store.count_panel_question_generations_today(user)

    # Return cached result immediately without consuming daily quota.
    cached = await store.get_cached_panel_questions(user, project_id, fp)
    if cached is not None:
        questions, model, created_at = cached
        return PanelQuestionsResponse(
            project_id=project_id,
            chapters_fingerprint=fp,
            status="ready",
            cached=True,
            model=model,
            daily_limit=PANEL_QUESTIONS_DAILY_LIMIT,
            generations_used_today=used_today,
            questions=questions,
            created_at=created_at,
        )

    if used_today >= PANEL_QUESTIONS_DAILY_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"You have reached today's limit of {PANEL_QUESTIONS_DAILY_LIMIT} panel question "
                "generations. Your cached questions remain available anytime."
            ),
        )

    # Load actual uploaded chapter bytes.
    chapter_blobs: dict[int, tuple[str, bytes]] = {}
    for ch in sorted(project.chapters, key=lambda c: c.number):
        if not ch.current_version_id:
            continue
        version, raw_bytes = await store.get_version_bytes(user, ch.current_version_id)
        chapter_blobs[ch.number] = (version.file_type, raw_bytes)

    excerpts = build_chapter_excerpts(project, chapter_blobs)
    if not excerpts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload at least one readable chapter draft before generating panel questions.",
        )

    questions, model = await generate_panel_questions_from_chapters(
        llm=llm,
        project=project,
        excerpts=excerpts,
    )
    created_at = await store.save_cached_panel_questions(
        user=user,
        project_id=project_id,
        chapters_fingerprint=fp,
        questions=questions,
        model=model,
    )
    return PanelQuestionsResponse(
        project_id=project_id,
        chapters_fingerprint=fp,
        status="ready",
        cached=False,
        model=model,
        daily_limit=PANEL_QUESTIONS_DAILY_LIMIT,
        generations_used_today=used_today + 1,
        questions=questions,
        created_at=created_at,
    )
