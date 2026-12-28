"""Background worker for document parsing and chapter vetting."""

import logging

from app.auth.jwt import CurrentUser
from app.config import get_settings
from app.db.repository import DataStore
from app.jobs.queue import JobQueue
from app.llm.base import LLMClient
from app.schemas.vetting import VettingIssueDraft, VettingOutput
from app.services.parsing.dispatcher import parse_chapter
from app.services.vetting.comparison import compare_reports
from app.services.vetting.engine import PROMPT_VERSION, vet_parsed_chapter

logger = logging.getLogger("projectvetter.worker")


async def run_vet_chapter_job(
    *,
    job_id: str,
    user: CurrentUser,
    chapter_id: str,
    version_id: str,
    store: DataStore,
    queue: JobQueue,
    llm: LLMClient,
) -> None:
    """Parse a chapter version, vet (or reuse cache), compare with prior version, and save."""
    settings = get_settings()
    try:
        chapter = await store.get_chapter(user, chapter_id)
        project = await store.get_current_project(user)
        if project is None:
            raise RuntimeError("Active project not found for vetting job.")

        previous_report = await store.get_latest_report(user, chapter_id)
        version, raw_bytes = await store.get_version_bytes(user, version_id)
        parsed = parse_chapter(version.file_type, raw_bytes)

        # Per-user cache check by extracted text hash so identical drafts never re-spend tokens.
        cached = await store.find_cached_report(
            user=user,
            text_hash=parsed.extracted_text_hash,
            chapter_type=chapter.chapter_type,
            prompt_version=PROMPT_VERSION,
        )
        if cached is not None and not parsed.is_too_short and not parsed.is_likely_scanned:
            cached_output = VettingOutput(
                overall_score=cached.overall_score,
                rubric_scores=cached.rubric_scores,
                summary=cached.summary,
                issues=[
                    VettingIssueDraft(
                        severity=i.severity,
                        category=i.category,
                        location_hint=i.location_hint,
                        explanation=i.explanation,
                        suggested_fix=i.suggested_fix,
                    )
                    for i in cached.issues
                ],
            )
            comparison = (
                compare_reports(previous_report, cached_output)
                if previous_report is not None
                else None
            )
            await store.supersede_chapter_issues(user, chapter_id)
            report = await store.clone_cached_report(
                user=user,
                chapter_id=chapter_id,
                version_id=version_id,
                cached=cached,
                comparison=comparison,
            )
            await queue.mark_completed(job_id, {"report_id": report.id, "cached": "true"})
            return

        run_result = await vet_parsed_chapter(
            llm=llm,
            topic=project.topic,
            department=project.department,
            chapter_title=chapter.title,
            chapter_type=chapter.chapter_type,
            parsed=parsed,
            max_input_chars=settings.llm_max_input_chars,
            max_output_tokens=settings.llm_max_output_tokens,
        )
        comparison = (
            compare_reports(previous_report, run_result.output)
            if previous_report is not None
            else None
        )
        await store.supersede_chapter_issues(user, chapter_id)
        report = await store.save_vetting_report(
            user=user,
            chapter_id=chapter_id,
            version_id=version_id,
            chapter_type=chapter.chapter_type,
            text_hash=parsed.extracted_text_hash,
            output=run_result.output,
            model=run_result.model,
            prompt_version=run_result.prompt_version,
            tokens_in=run_result.tokens_in,
            tokens_out=run_result.tokens_out,
            comparison=comparison,
        )
        await queue.mark_completed(job_id, {"report_id": report.id, "cached": "false"})
    except Exception as exc:
        logger.exception("Vetting job %s failed", job_id)
        await queue.mark_failed(job_id, str(exc))
        try:
            await store.set_chapter_status(user, chapter_id, "uploaded")
        except Exception:  # noqa: S110
            pass
