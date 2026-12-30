"""Authenticated download endpoints for readiness reports, slides, questions, and ZIP packs."""

import hashlib
import json
from collections.abc import Callable

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.schemas.panel_questions import PanelQuestionItem
from app.schemas.project import ProjectResponse
from app.schemas.vetting import VettingReportResponse
from app.services.exports import (
    build_export_filename,
    generate_chapter_report_docx,
    generate_chapter_report_pdf,
    generate_defense_pack_zip,
    generate_defense_slides_pptx,
    generate_questions_docx,
    generate_questions_pdf,
    generate_readiness_pdf,
)
from app.services.panel_questions import compute_chapters_fingerprint
from app.services.rate_limit import export_rate_limiter

router = APIRouter(tags=["exports"])

_PDF_MIME = "application/pdf"
_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
_ZIP_MIME = "application/zip"

# Cache generated project export artifacts keyed by (user_id, project_id, kind, fingerprint).
# Automatically regenerates whenever any chapter version, status, or report changes.
_artifact_cache: dict[tuple[str, str, str, str], bytes] = {}
_MAX_CACHED_ARTIFACTS = 64


def reset_export_artifact_cache() -> None:
    _artifact_cache.clear()


def _project_fingerprint(
    project: ProjectResponse,
    reports: dict[str, VettingReportResponse | None],
    threshold: int,
) -> str:
    payload = {
        "topic": project.topic,
        "school": project.school,
        "department": project.department,
        "supervisor": project.supervisor_name,
        "threshold": threshold,
        "chapters": [
            {
                "id": ch.id,
                "number": ch.number,
                "title": ch.title,
                "status": ch.status,
                "version": ch.current_version_id,
                "report": rep.id if (rep := reports.get(ch.id)) is not None else None,
            }
            for ch in project.chapters
        ],
    }
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def _get_or_build_artifact(
    *,
    user_id: str,
    project_id: str,
    kind: str,
    fingerprint: str,
    builder: Callable[[], bytes],
) -> tuple[bytes, str]:
    key = (user_id, project_id, kind, fingerprint)
    cached = _artifact_cache.get(key)
    if cached is not None:
        return cached, "HIT"
    data = builder()
    if len(_artifact_cache) >= _MAX_CACHED_ARTIFACTS:
        _artifact_cache.pop(next(iter(_artifact_cache)))
    _artifact_cache[key] = data
    return data, "MISS"


async def _load_owned_project_context(
    user: CurrentUser,
    project_id: str,
    store: DataStore,
) -> tuple[str | None, ProjectResponse, dict[str, VettingReportResponse | None], int]:
    export_rate_limiter.check(f"export:{user.user_id}")
    project = await store.get_current_project(user)
    if project is None or project.id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    profile = await store.get_profile(user)
    cfg = await store.get_public_config()
    reports: dict[str, VettingReportResponse | None] = {}
    for ch in project.chapters:
        reports[ch.id] = await store.get_latest_report(user, ch.id)
    return profile.username, project, reports, cfg.ready_score_threshold


def _attachment_response(
    data: bytes, media_type: str, filename: str, cache_status: str | None = None
) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    if cache_status:
        headers["X-Export-Cache"] = cache_status
    return Response(content=data, media_type=media_type, headers=headers)


@router.get("/projects/{project_id}/export/readiness.pdf")
async def export_readiness_pdf(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    username, project, reports, threshold = await _load_owned_project_context(
        user, project_id, store
    )
    fp = _project_fingerprint(project, reports, threshold)
    pdf_bytes, cache_status = _get_or_build_artifact(
        user_id=user.user_id,
        project_id=project_id,
        kind="readiness.pdf",
        fingerprint=fp,
        builder=lambda: generate_readiness_pdf(project, reports, threshold),
    )
    return _attachment_response(
        pdf_bytes,
        _PDF_MIME,
        build_export_filename(username, "ReadinessReport", "pdf"),
        cache_status,
    )


@router.get("/projects/{project_id}/export/slides.pptx")
async def export_defense_slides_pptx(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    username, project, reports, threshold = await _load_owned_project_context(
        user, project_id, store
    )
    fp = _project_fingerprint(project, reports, threshold)
    pptx_bytes, cache_status = _get_or_build_artifact(
        user_id=user.user_id,
        project_id=project_id,
        kind="slides.pptx",
        fingerprint=fp,
        builder=lambda: generate_defense_slides_pptx(project, reports),
    )
    return _attachment_response(
        pptx_bytes,
        _PPTX_MIME,
        build_export_filename(username, "DefenseSlides", "pptx"),
        cache_status,
    )


async def _load_cached_panel_questions(
    user: CurrentUser,
    project: ProjectResponse,
    store: DataStore,
) -> tuple[list[PanelQuestionItem] | None, str]:
    q_fp = compute_chapters_fingerprint(project)
    cached = await store.get_cached_panel_questions(user, project.id, q_fp)
    if cached is None:
        return None, "none"
    questions, _, created_at = cached
    return questions, f"{q_fp}:{created_at}"


@router.get("/projects/{project_id}/export/questions.pdf")
async def export_mock_questions_pdf(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    username, project, reports, threshold = await _load_owned_project_context(
        user, project_id, store
    )
    cached_q, q_tag = await _load_cached_panel_questions(user, project, store)
    fp = f"{_project_fingerprint(project, reports, threshold)}:{q_tag}"
    pdf_bytes, cache_status = _get_or_build_artifact(
        user_id=user.user_id,
        project_id=project_id,
        kind="questions.pdf",
        fingerprint=fp,
        builder=lambda: generate_questions_pdf(project, reports, cached_q),
    )
    return _attachment_response(
        pdf_bytes,
        _PDF_MIME,
        build_export_filename(username, "LikelyPanelQuestions", "pdf"),
        cache_status,
    )


@router.get("/projects/{project_id}/export/questions.docx")
async def export_mock_questions_docx(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    username, project, reports, threshold = await _load_owned_project_context(
        user, project_id, store
    )
    cached_q, q_tag = await _load_cached_panel_questions(user, project, store)
    fp = f"{_project_fingerprint(project, reports, threshold)}:{q_tag}"
    docx_bytes, cache_status = _get_or_build_artifact(
        user_id=user.user_id,
        project_id=project_id,
        kind="questions.docx",
        fingerprint=fp,
        builder=lambda: generate_questions_docx(project, reports, cached_q),
    )
    return _attachment_response(
        docx_bytes,
        _DOCX_MIME,
        build_export_filename(username, "LikelyPanelQuestions", "docx"),
        cache_status,
    )


@router.get("/projects/{project_id}/export/all.zip")
async def export_defense_pack_zip(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    username, project, reports, threshold = await _load_owned_project_context(
        user, project_id, store
    )
    cached_q, q_tag = await _load_cached_panel_questions(user, project, store)
    fp = f"{_project_fingerprint(project, reports, threshold)}:{q_tag}"
    zip_bytes, cache_status = _get_or_build_artifact(
        user_id=user.user_id,
        project_id=project_id,
        kind="all.zip",
        fingerprint=fp,
        builder=lambda: generate_defense_pack_zip(
            username=username,
            project=project,
            reports_by_chapter=reports,
            ready_score_threshold=threshold,
            cached_questions=cached_q,
        ),
    )
    return _attachment_response(
        zip_bytes,
        _ZIP_MIME,
        build_export_filename(username, "DefensePack", "zip"),
        cache_status,
    )


@router.get("/chapters/{chapter_id}/export/report.pdf")
async def export_chapter_report_pdf(
    chapter_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    chapter = await store.get_chapter(user, chapter_id)
    project = await store.get_current_project(user)
    if project is None or project.id != chapter.project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    report = await store.get_latest_report(user, chapter_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No review report is ready for this chapter yet.",
        )
    profile = await store.get_profile(user)
    pdf_bytes = generate_chapter_report_pdf(project, chapter, report)
    return _attachment_response(
        pdf_bytes,
        _PDF_MIME,
        build_export_filename(profile.username, f"Chapter{chapter.number}Review", "pdf"),
    )


@router.get("/chapters/{chapter_id}/export/report.docx")
async def export_chapter_report_docx(
    chapter_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    chapter = await store.get_chapter(user, chapter_id)
    project = await store.get_current_project(user)
    if project is None or project.id != chapter.project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    report = await store.get_latest_report(user, chapter_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No review report is ready for this chapter yet.",
        )
    profile = await store.get_profile(user)
    docx_bytes = generate_chapter_report_docx(project, chapter, report)
    return _attachment_response(
        docx_bytes,
        _DOCX_MIME,
        build_export_filename(profile.username, f"Chapter{chapter.number}Review", "docx"),
    )
