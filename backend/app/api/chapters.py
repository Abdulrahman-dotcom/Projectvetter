from fastapi import APIRouter, Depends, File, Header, UploadFile, status

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.jobs.queue import JobQueue, get_job_queue
from app.jobs.worker import run_vet_chapter_job
from app.llm.factory import get_llm_client
from app.schemas.project import ChapterResponse, ChapterUpdate, ChapterVersionResponse
from app.services.billing_store import BillingStore, get_billing_store
from app.services.entitlements import enforce_entitlement
from app.services.parsing.dispatcher import parse_chapter
from app.services.rate_limit import upload_rate_limiter
from app.services.upload_security import enforce_document_limits, validate_chapter_upload

router = APIRouter(prefix="/chapters", tags=["chapters"])

# Per-process idempotency cache so double-clicks never create duplicate versions or double-charge.
_upload_idempotency_cache: dict[tuple[str, str, str], ChapterVersionResponse] = {}


def reset_upload_idempotency_cache() -> None:
    _upload_idempotency_cache.clear()


@router.get("/{chapter_id}", response_model=ChapterResponse)
async def get_chapter(
    chapter_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ChapterResponse:
    return await store.get_chapter(user, chapter_id)


@router.patch("/{chapter_id}", response_model=ChapterResponse)
async def update_chapter(
    chapter_id: str,
    body: ChapterUpdate,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ChapterResponse:
    return await store.update_chapter(user, chapter_id, body)


@router.get("/{chapter_id}/versions", response_model=list[ChapterVersionResponse])
async def list_chapter_versions(
    chapter_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> list[ChapterVersionResponse]:
    return await store.list_chapter_versions(user, chapter_id)


@router.post(
    "/{chapter_id}/versions",
    response_model=ChapterVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_chapter(
    chapter_id: str,
    file: UploadFile = File(...),  # noqa: B008
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    queue: JobQueue = Depends(get_job_queue),  # noqa: B008
    billing: BillingStore = Depends(get_billing_store),  # noqa: B008
) -> ChapterVersionResponse:
    clean_key = (idempotency_key or "").strip()[:128]
    if clean_key:
        cached_resp = _upload_idempotency_cache.get((user.user_id, chapter_id, clean_key))
        if cached_resp is not None:
            return cached_resp

    upload_rate_limiter.check(f"upload:{user.user_id}")
    await store.get_chapter(user, chapter_id)
    enforce_entitlement(user=user, action="vet_run", billing=billing, chapter_id=chapter_id)
    cfg = await store.get_public_config()
    raw = await file.read()
    validated = validate_chapter_upload(
        filename=file.filename,
        content=raw,
        max_upload_mb=cfg.max_upload_mb,
    )
    # Enforce page & word caps before storing or consuming AI quota.
    try:
        parsed_preview = parse_chapter(validated.file_type, validated.content)
        enforce_document_limits(
            word_count=parsed_preview.word_count,
            page_count=parsed_preview.page_count,
        )
    except Exception as exc:
        from fastapi import HTTPException

        if isinstance(exc, HTTPException):
            raise
    version = await store.upload_chapter_version(
        user=user,
        chapter_id=chapter_id,
        filename=validated.filename,
        file_type=validated.file_type,
        content=validated.content,
        content_hash=validated.content_hash,
    )
    billing.record_usage(user.user_id, "vet_run", chapter_id=chapter_id)
    await store.set_chapter_status(user, chapter_id, "vetting")
    job = await queue.enqueue(
        user_id=user.user_id,
        job_type="vet_chapter",
        payload={"chapter_id": chapter_id, "version_id": version.id},
        idempotency_key=f"vet:{version.id}",
    )
    # Run vetting inside the request so serverless runtimes (e.g. Vercel) never drop
    # background work or lose in-memory job status across instances.
    await run_vet_chapter_job(
        job_id=job.id,
        user=user,
        chapter_id=chapter_id,
        version_id=version.id,
        store=store,
        queue=queue,
        llm=get_llm_client(),
    )
    response = version.model_copy(update={"job_id": job.id})
    if clean_key:
        _upload_idempotency_cache[(user.user_id, chapter_id, clean_key)] = response
    return response
