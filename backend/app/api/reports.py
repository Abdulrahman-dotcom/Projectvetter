from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.jobs.queue import JobQueue, get_job_queue
from app.schemas.project import ChapterResponse
from app.schemas.vetting import JobStatusResponse, MarkReadyRequest, VettingReportResponse

router = APIRouter(tags=["reports"])


@router.get("/chapters/{chapter_id}/report", response_model=VettingReportResponse)
async def get_latest_chapter_report(
    chapter_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> VettingReportResponse:
    report = await store.get_latest_report(user, chapter_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No review report is ready for this chapter yet.",
        )
    return report


@router.get("/versions/{version_id}/report", response_model=VettingReportResponse)
async def get_version_report(
    version_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> VettingReportResponse:
    report = await store.get_version_report(user, version_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No review report found for this chapter version.",
        )
    return report


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    queue: JobQueue = Depends(get_job_queue),  # noqa: B008
) -> JobStatusResponse:
    job = await queue.get_job(user.user_id, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return job.to_response()


@router.post("/chapters/{chapter_id}/mark-ready", response_model=ChapterResponse)
async def mark_chapter_ready(
    chapter_id: str,
    body: MarkReadyRequest,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ChapterResponse:
    return await store.mark_chapter_ready(
        user=user,
        chapter_id=chapter_id,
        ready=body.ready,
        acknowledge_below_threshold=body.acknowledge_below_threshold,
    )
