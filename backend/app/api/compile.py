"""Owner-only endpoints to preview and compile a full merged final-year project (.docx / .pdf)."""

from __future__ import annotations

import atexit
import hashlib
import json
import math
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.schemas.project import ProjectResponse
from app.services.compiler.engine import (
    ChapterInput,
    build_compile_filename,
    compile_project_docx,
    compile_project_pdf,
    libreoffice_available,
)
from app.services.compiler.templates import COMPILE_TEMPLATES, get_compile_template
from app.services.rate_limit import export_rate_limiter

router = APIRouter(tags=["compile"])

_PDF_ONLY_WORD_MSG = (
    "Some chapters were uploaded as PDF, so only a PDF can be compiled. "
    "Upload Word versions to get an editable file."
)
_PDF_COMING_SOON_MSG = "PDF export is coming soon. Download the Word version for now."
_MAX_TOTAL_COMPILE_BYTES = 40 * 1024 * 1024  # 40 MB combined cap

# Private temp-file cache on disk (0 MB resident RAM for 512 MB containers;
# owner-only keyed by user_id; auto-expires after 30 minutes; capped at 8 entries / 64 MB disk).
_CACHE_TTL_SECONDS = 1800
_MAX_CACHE_ENTRIES = 8
_MAX_CACHE_TOTAL_BYTES = 64 * 1024 * 1024
_CACHE_DIR = Path(tempfile.mkdtemp(prefix="pv-compile-cache-"))
try:
    os.chmod(_CACHE_DIR, 0o700)
except OSError:
    pass
atexit.register(lambda: shutil.rmtree(_CACHE_DIR, ignore_errors=True))

# Key: (user_id, project_id, kind, fp) -> (expires_at, file_path, size_bytes)
_compile_cache: dict[tuple[str, str, str, str], tuple[float, Path, int]] = {}


def reset_compile_cache() -> None:
    for _, path, _ in list(_compile_cache.values()):
        path.unlink(missing_ok=True)
    _compile_cache.clear()


def _prune_compile_cache(now: float) -> None:
    expired = [k for k, (exp, _, _) in _compile_cache.items() if exp <= now]
    for k in expired:
        _, path, _ = _compile_cache.pop(k)
        path.unlink(missing_ok=True)

    def _total_bytes() -> int:
        return sum(sz for _, _, sz in _compile_cache.values())

    while len(_compile_cache) > _MAX_CACHE_ENTRIES or _total_bytes() > _MAX_CACHE_TOTAL_BYTES:
        if not _compile_cache:
            break
        oldest_key = min(_compile_cache.items(), key=lambda item: item[1][0])[0]
        _, path, _ = _compile_cache.pop(oldest_key)
        path.unlink(missing_ok=True)


def _get_cached_compile(cache_key: tuple[str, str, str, str]) -> bytes | None:
    now = time.monotonic()
    _prune_compile_cache(now)
    entry = _compile_cache.get(cache_key)
    if entry is None:
        return None
    exp, path, _ = entry
    if exp <= now or not path.exists():
        _compile_cache.pop(cache_key, None)
        path.unlink(missing_ok=True)
        return None
    return path.read_bytes()


def _set_cached_compile(cache_key: tuple[str, str, str, str], payload: bytes) -> None:
    if len(payload) > _MAX_CACHE_TOTAL_BYTES:
        return
    now = time.monotonic()
    _prune_compile_cache(now)
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256("|".join(cache_key).encode("utf-8")).hexdigest()[:32]
    path = _CACHE_DIR / f"{digest}.{cache_key[2]}"
    path.write_bytes(payload)
    _compile_cache[cache_key] = (now + _CACHE_TTL_SECONDS, path, len(payload))
    _prune_compile_cache(now)


class CompileSectionInfo(BaseModel):
    key: str
    label: str
    included: bool
    optional: bool = False
    missing_hint: str = ""


class CompileTemplateInfo(BaseModel):
    id: str
    label: str
    description: str
    line_spacing: float
    note: str


class CompilePreviewResponse(BaseModel):
    project_id: str
    has_all_five_chapters: bool
    missing_chapters: list[int] = Field(default_factory=list)
    can_compile_docx: bool
    docx_disabled_reason: str = ""
    can_compile_pdf: bool
    pdf_disabled_reason: str = ""
    pdf_engine: Literal["libreoffice", "pypdf_reportlab"]
    is_draft: bool
    open_notes_count: int
    estimated_pages: int
    sections: list[CompileSectionInfo] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    templates: list[CompileTemplateInfo] = Field(default_factory=list)
    project: ProjectResponse


async def _load_owned_project_and_versions(
    user: CurrentUser,
    store: DataStore,
    project_id: str,
) -> tuple[ProjectResponse, list[ChapterInput], list[int], int]:
    """Load owned project, latest uploaded chapter bytes (if present), missing nums, open notes."""
    project = await store.get_current_project(user)
    if project is None or project.id != project_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    ordered_chapters = sorted(project.chapters, key=lambda c: c.number)
    missing: list[int] = []
    inputs: list[ChapterInput] = []
    open_notes = 0
    total_bytes = 0

    for ch in ordered_chapters:
        rep = await store.get_latest_report(user, ch.id)
        if rep is not None:
            open_notes += sum(1 for i in rep.issues if i.status == "open")

        if not ch.current_version_id:
            missing.append(ch.number)
            continue
        version, raw_bytes = await store.get_version_bytes(user, ch.current_version_id)
        total_bytes += len(raw_bytes)
        if total_bytes > _MAX_TOTAL_COMPILE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Combined chapter files exceed the 40 MB compilation limit.",
            )
        inputs.append(
            ChapterInput(
                chapter=ch,
                file_type=version.file_type,
                content=raw_bytes,
                filename=version.original_filename,
            )
        )

    return project, inputs, missing, open_notes


def _compile_fingerprint(
    project: ProjectResponse,
    inputs: list[ChapterInput],
    template_id: str,
    is_draft: bool,
) -> str:
    payload = {
        "topic": project.topic,
        "school": project.school,
        "department": project.department,
        "supervisor_name": project.supervisor_name,
        "student_full_name": project.student_full_name,
        "matric_number": project.matric_number,
        "faculty": project.faculty,
        "degree": project.degree,
        "submission_month": project.submission_month,
        "submission_year": project.submission_year,
        "dedication": project.dedication,
        "acknowledgements": project.acknowledgements,
        "abstract": project.abstract,
        "signatories": [s.model_dump() for s in project.signatories],
        "template_id": template_id,
        "is_draft": is_draft,
        "versions": [
            {"ch": c.chapter.number, "title": c.chapter.title, "vid": c.chapter.current_version_id}
            for c in inputs
        ],
    }
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


@router.get("/projects/{project_id}/compile/preview", response_model=CompilePreviewResponse)
async def preview_compile(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> CompilePreviewResponse:
    project, inputs, missing, open_notes = await _load_owned_project_and_versions(
        user, store, project_id
    )
    has_all_five = len(missing) == 0 and len(inputs) == 5
    has_pdf_chapter = any(c.file_type == "pdf" for c in inputs)
    has_docx_chapter = any(c.file_type == "docx" for c in inputs)
    has_libreoffice = libreoffice_available()
    is_draft = open_notes > 0

    warnings: list[str] = []
    if not has_all_five:
        missing_str = ", ".join(f"Chapter {n}" for n in missing)
        warnings.append(
            f"Upload all 5 chapters to compile your full project (missing: {missing_str})."
        )
    if is_draft:
        note_word = "note" if open_notes == 1 else "notes"
        warnings.append(
            f"{open_notes} open review {note_word} remain — "
            "your compiled cover will be stamped DRAFT."
        )
    if has_pdf_chapter:
        warnings.append(_PDF_ONLY_WORD_MSG)

    can_docx = has_all_five and not has_pdf_chapter
    docx_reason = ""
    if not has_all_five:
        docx_reason = "Upload all 5 chapters before compiling."
    elif has_pdf_chapter:
        docx_reason = _PDF_ONLY_WORD_MSG

    # Only allow PDF when LibreOffice is installed on the host OR all 5 chapters are already PDF.
    # Otherwise disable PDF so students never get a PDF missing tables, images, or equations.
    pdf_blocked_no_lo = has_all_five and has_docx_chapter and not has_libreoffice
    can_pdf = has_all_five and not pdf_blocked_no_lo
    pdf_reason = ""
    if not has_all_five:
        pdf_reason = "Upload all 5 chapters before compiling."
    elif pdf_blocked_no_lo:
        pdf_reason = _PDF_COMING_SOON_MSG
        warnings.append(_PDF_COMING_SOON_MSG)

    sections = [
        CompileSectionInfo(key="title_page", label="Title Page", included=True),
        CompileSectionInfo(key="declaration", label="Declaration Page", included=True),
        CompileSectionInfo(key="certification", label="Certification Page", included=True),
        CompileSectionInfo(
            key="dedication",
            label="Dedication",
            included=bool(project.dedication.strip()),
            optional=True,
            missing_hint="Skipped (add your own text in Project Details to include it)",
        ),
        CompileSectionInfo(
            key="acknowledgements",
            label="Acknowledgements",
            included=bool(project.acknowledgements.strip()),
            optional=True,
            missing_hint="Skipped (add your own text in Project Details to include it)",
        ),
        CompileSectionInfo(
            key="abstract",
            label="Abstract",
            included=bool(project.abstract.strip()),
            optional=True,
            missing_hint="Skipped (add your own abstract in Project Details to include it)",
        ),
        CompileSectionInfo(key="toc", label="Table of Contents", included=True),
        CompileSectionInfo(
            key="chapters",
            label=f"Chapters 1–5 ({len(inputs)}/5 uploaded)",
            included=has_all_five,
        ),
    ]

    front_pages = 4 + sum(
        1
        for text in (project.dedication, project.acknowledgements, project.abstract)
        if text.strip()
    )
    est_chapter_pages = sum(max(2, math.ceil(len(c.content) / 6000)) for c in inputs)
    estimated_pages = front_pages + est_chapter_pages

    templates = [
        CompileTemplateInfo(
            id=t.id,
            label=t.label,
            description=t.description,
            line_spacing=t.line_spacing,
            note=t.note,
        )
        for t in COMPILE_TEMPLATES.values()
    ]

    return CompilePreviewResponse(
        project_id=project.id,
        has_all_five_chapters=has_all_five,
        missing_chapters=missing,
        can_compile_docx=can_docx,
        docx_disabled_reason=docx_reason,
        can_compile_pdf=can_pdf,
        pdf_disabled_reason=pdf_reason,
        pdf_engine="libreoffice" if libreoffice_available() else "pypdf_reportlab",
        is_draft=is_draft,
        open_notes_count=open_notes,
        estimated_pages=estimated_pages,
        sections=sections,
        warnings=warnings,
        templates=templates,
        project=project,
    )


@router.post("/projects/{project_id}/compile/docx")
async def compile_docx_endpoint(
    project_id: str,
    template: str | None = Query(default=None),
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    export_rate_limiter.check(f"compile:{user.user_id}")
    project, inputs, missing, open_notes = await _load_owned_project_and_versions(
        user, store, project_id
    )
    if missing or len(inputs) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload all 5 chapters before compiling your full project.",
        )
    if any(c.file_type == "pdf" for c in inputs):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_PDF_ONLY_WORD_MSG,
        )

    tpl = get_compile_template(template or project.compile_template)
    is_draft = open_notes > 0
    fp = _compile_fingerprint(project, inputs, tpl.id, is_draft)
    cache_key = (user.user_id, project.id, "docx", fp)
    cached = _get_cached_compile(cache_key)
    cache_state = "HIT" if cached is not None else "MISS"
    if cached is None:
        cached = compile_project_docx(
            project=project,
            chapters=inputs,
            is_draft=is_draft,
            template_id=tpl.id,
        )
        _set_cached_compile(cache_key, cached)

    profile = await store.get_profile(user)
    filename = build_compile_filename(profile.username, project.topic, "docx")
    return Response(
        content=cached,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Compile-Cache": cache_state,
        },
    )


@router.post("/projects/{project_id}/compile/pdf")
async def compile_pdf_endpoint(
    project_id: str,
    template: str | None = Query(default=None),
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> Response:
    export_rate_limiter.check(f"compile:{user.user_id}")
    project, inputs, missing, open_notes = await _load_owned_project_and_versions(
        user, store, project_id
    )
    if missing or len(inputs) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload all 5 chapters before compiling your full project.",
        )
    if any(c.file_type == "docx" for c in inputs) and not libreoffice_available():
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=_PDF_COMING_SOON_MSG,
        )

    tpl = get_compile_template(template or project.compile_template)
    is_draft = open_notes > 0
    fp = _compile_fingerprint(project, inputs, tpl.id, is_draft)
    cache_key = (user.user_id, project.id, "pdf", fp)
    cached = _get_cached_compile(cache_key)
    cache_state = "HIT" if cached is not None else "MISS"
    if cached is None:
        cached = compile_project_pdf(
            project=project,
            chapters=inputs,
            is_draft=is_draft,
            template_id=tpl.id,
        )
        _set_cached_compile(cache_key, cached)

    profile = await store.get_profile(user)
    filename = build_compile_filename(profile.username, project.topic, "pdf")
    return Response(
        content=cached,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Compile-Cache": cache_state,
        },
    )
