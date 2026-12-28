import hashlib
import io

from docx import Document
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from app.auth.jwt import CurrentUser, get_current_user
from app.db.repository import DataStore, get_data_store
from app.jobs.queue import JobQueue, get_job_queue
from app.jobs.worker import run_vet_chapter_job
from app.llm.factory import get_llm_client
from app.schemas.project import (
    ChapterResponse,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("/current", response_model=ProjectResponse | None)
async def get_current_project(
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ProjectResponse | None:
    return await store.get_current_project(user)


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ProjectResponse:
    return await store.create_project(user, body)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    body: ProjectUpdate,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> ProjectResponse:
    return await store.update_project(user, project_id, body)


class SampleChapterResponse(BaseModel):
    project_id: str
    chapter_id: str
    version_id: str
    report_ready: bool = True


def _build_sample_chapter_docx() -> bytes:
    doc = Document()
    doc.add_heading("CHAPTER ONE: INTRODUCTION", level=1)
    doc.add_heading("1.1 Background to the Study", level=2)
    doc.add_paragraph(
        "Post-harvest losses of perishable vegetables such as tomatoes and peppers remain a major "
        "challenge for smallholder farmers in Oyo State, Nigeria. Inadequate cold-chain storage "
        "infrastructure and unreliable grid electricity force farmers to sell produce at low "
        "farm-gate prices shortly after harvest (Adebayo, 2022; Okafor & Musa, 2023)."
    )
    doc.add_heading("1.2 Statement of the Problem", level=2)
    doc.add_paragraph(
        "Existing diesel-powered cold rooms are expensive to operate and maintain for rural "
        "cooperatives, while evaporative coolers struggle during high-humidity rainy months. "
        "There is a need for an affordable, off-grid solar-powered cold storage unit tailored to "
        "rural markets in South-West Nigeria."
    )
    doc.add_heading("1.3 Aim and Objectives of the Study", level=2)
    doc.add_paragraph(
        "The aim of this study is to design, fabricate, and evaluate a 500 kg solar-powered cold "
        "storage unit for perishable agricultural produce. The specific objectives are to: "
        "(i) size the thermal load and photovoltaic battery bank for Oyo State ambient conditions, "
        "(ii) fabricate the insulated storage chamber using locally sourced polyurethane panels, "
        "and (iii) evaluate temperature stability and tomato shelf-life compared with ambient."
    )
    doc.add_heading("References", level=2)
    doc.add_paragraph(
        "Adebayo, T. O. (2022). Post-harvest tomato losses among smallholder farmers in Oyo State. "
        "Nigerian Journal of Agricultural Engineering, 14(2), 45-56."
    )
    doc.add_paragraph(
        "Okafor, C. N., & Musa, I. (2023). Off-grid solar refrigeration for rural food chains in "
        "West Africa. Renewable Energy Systems Review, 9(1), 12-24."
    )
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@router.post("/sample", response_model=SampleChapterResponse, status_code=status.HTTP_201_CREATED)
async def try_sample_chapter(
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
    queue: JobQueue = Depends(get_job_queue),  # noqa: B008
) -> SampleChapterResponse:
    """Create a sample project (if needed) and vet a sample Chapter 1 for instant onboarding."""
    project = await store.get_current_project(user)
    if project is None:
        project = await store.create_project(
            user,
            ProjectCreate(
                topic=(
                    "Design and Evaluation of a Solar-Powered Cold Storage Unit for "
                    "Perishable Produce in Oyo State"
                ),
                school="University of Ibadan",
                department="Agricultural & Environmental Engineering",
                supervisor_name="Dr. Sample Supervisor",
            ),
        )
    chapter = project.chapters[0]
    content = _build_sample_chapter_docx()
    content_hash = hashlib.sha256(content).hexdigest()
    version = await store.upload_chapter_version(
        user=user,
        chapter_id=chapter.id,
        filename="Sample_Chapter1_Introduction.docx",
        file_type="docx",
        content=content,
        content_hash=content_hash,
    )
    await store.set_chapter_status(user, chapter.id, "vetting")
    job = await queue.enqueue(
        user_id=user.user_id,
        job_type="vet_chapter",
        payload={"chapter_id": chapter.id, "version_id": version.id},
        idempotency_key=f"sample-vet:{version.id}",
    )
    await run_vet_chapter_job(
        job_id=job.id,
        user=user,
        chapter_id=chapter.id,
        version_id=version.id,
        store=store,
        queue=queue,
        llm=get_llm_client(),
    )
    return SampleChapterResponse(
        project_id=project.id,
        chapter_id=chapter.id,
        version_id=version.id,
        report_ready=True,
    )


@router.get("/{project_id}/chapters", response_model=list[ChapterResponse])
async def list_project_chapters(
    project_id: str,
    user: CurrentUser = Depends(get_current_user),  # noqa: B008
    store: DataStore = Depends(get_data_store),  # noqa: B008
) -> list[ChapterResponse]:
    return await store.list_chapters(user, project_id)
