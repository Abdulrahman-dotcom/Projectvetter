from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.config import ChapterStatus

ExportStatus = Literal["queued", "processing", "completed", "failed"]


class ChapterReadinessItem(BaseModel):
    id: str
    number: int = Field(ge=1, le=5)
    title: str
    status: ChapterStatus
    latest_score: int | None = None
    open_issues_count: int = 0
    top_open_note: str | None = None
    marked_ready_manually: bool = False
    below_recommended_threshold: bool = False


class ExportCreateRequest(BaseModel):
    template: str = Field(default="general_academic", max_length=80)


class ExportResponse(BaseModel):
    id: str
    project_id: str
    template: str
    status: ExportStatus
    formatly_job_id: str | None = None
    integrity: dict[str, str] | None = None
    download_url: str | None = None
    created_at: datetime


class ProjectReadinessResponse(BaseModel):
    project_id: str
    project_topic: str
    unlocked: bool
    defense_ready: bool = False
    open_issues_count: int = 0
    ready_count: int
    total_chapters: int = 5
    ready_score_threshold: int = 75
    formatting_enabled: bool = False
    payments_enabled: bool = False
    next_unfinished_chapter: ChapterReadinessItem | None = None
    chapters: list[ChapterReadinessItem]
    exports: list[ExportResponse] = Field(default_factory=list)
