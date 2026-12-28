import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.jwt import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.db.repository import DataStore, get_data_store
from app.schemas.submit import (
    ChapterReadinessItem,
    ExportCreateRequest,
    ExportResponse,
    ExportStatus,
    ProjectReadinessResponse,
)
from app.services.billing_store import BillingStore, get_billing_store
from app.services.entitlements import enforce_entitlement
from app.services.formatly_client import FormatlyClient

router = APIRouter(tags=["submit"])

# In-memory export registry for local/test mode (isolated per user_id).
_exports: dict[str, tuple[str, ExportResponse]] = {}


def reset_exports_store() -> None:
    _exports.clear()


async def _build_readiness(
    *,
    user: CurrentUser,
    project_id: str,
    store: DataStore,
    billing: BillingStore,
) -> ProjectReadinessResponse:
    project = await store.get_current_project(user)
    if project is None or project.id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    cfg = await store.get_public_config()
    threshold = cfg.ready_score_threshold
    items: list[ChapterReadinessItem] = []

    for ch in project.chapters:
        report = await store.get_latest_report(user, ch.id)
        score = report.overall_score if report else None
        open_issues = [i for i in (report.issues if report else []) if i.status == "open"]
        below = score is not None and score < threshold
        items.append(
            ChapterReadinessItem(
                id=ch.id,
                number=ch.number,
                title=ch.title,
                status=ch.status,
                latest_score=score,
                open_issues_count=len(open_issues),
                top_open_note=open_issues[0].suggested_fix if open_issues else None,
                marked_ready_manually=ch.marked_ready_manually,
                below_recommended_threshold=below,
            )
        )

    ready_count = sum(1 for item in items if item.status == "ready")
    total_open_issues = sum(item.open_issues_count for item in items)
    unlocked = len(items) == 5 and ready_count == 5
    defense_ready = unlocked and total_open_issues == 0
    next_unfinished = next((item for item in items if item.status != "ready"), None)
    project_exports = sorted(
        [
            exp
            for owner_id, exp in _exports.values()
            if owner_id == user.user_id and exp.project_id == project_id
        ],
        key=lambda e: e.created_at,
        reverse=True,
    )

    return ProjectReadinessResponse(
        project_id=project.id,
        project_topic=project.topic,
        unlocked=unlocked,
        defense_ready=defense_ready,
        open_issues_count=total_open_issues,
        ready_count=ready_count,
        total_chapters=len(items),
        ready_score_threshold=threshold,
        formatting_enabled=billing.config.formatting_enabled,
        payments_enabled=billing.config.payments_enabled,
        next_unfinished_chapter=next_unfinished,
        chapters=items,
        exports=project_exports,
    )


@router.get("/projects/{project_id}/readiness", response_model=ProjectReadinessResponse)
async def get_project_readiness(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
) -> ProjectReadinessResponse:
    return await _build_readiness(user=user, project_id=project_id, store=store, billing=billing)


@router.post(
    "/projects/{project_id}/exports",
    response_model=ExportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_project_export(
    project_id: str,
    body: ExportCreateRequest,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> ExportResponse:
    readiness = await _build_readiness(
        user=user, project_id=project_id, store=store, billing=billing
    )
    if not readiness.formatting_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Final Submission formatting is not enabled yet. "
                "Your chapters are saved and ready for when it launches."
            ),
        )
    if not readiness.unlocked:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Final Submission is locked until all 5 chapters are ready "
                f"({readiness.ready_count} of 5 ready)."
            ),
        )

    enforce_entitlement(user=user, action="export", billing=billing)

    client = FormatlyClient(settings)
    job = await client.submit_job(project_id=project_id, template=body.template)
    status_map: dict[str, ExportStatus] = {
        "queued": "queued",
        "processing": "processing",
        "completed": "completed",
        "failed": "failed",
    }
    export_status: ExportStatus = status_map.get(job.status, "queued")
    export = ExportResponse(
        id=str(uuid.uuid4()),
        project_id=project_id,
        template=body.template,
        status=export_status,
        formatly_job_id=job.job_id,
        integrity=job.integrity,
        download_url=job.download_url,
        created_at=datetime.now(UTC),
    )
    _exports[export.id] = (user.user_id, export)
    billing.record_usage(user.user_id, "export")
    return export


@router.get("/exports/{export_id}", response_model=ExportResponse)
async def get_export(
    export_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
) -> ExportResponse:
    entry = _exports.get(export_id)
    if entry is None or entry[0] != user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export not found.")
    return entry[1]
