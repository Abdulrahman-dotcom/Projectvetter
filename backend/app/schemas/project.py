from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.config import ChapterStatus, ChapterType, FileType


class ProjectCreate(BaseModel):
    topic: str = Field(min_length=5, max_length=300)
    school: str = Field(min_length=2, max_length=160)
    department: str = Field(min_length=2, max_length=160)
    supervisor_name: str = Field(default="", max_length=120)
    chapter_titles: list[str] | None = Field(default=None, min_length=5, max_length=5)


class ProjectUpdate(BaseModel):
    topic: str | None = Field(default=None, min_length=5, max_length=300)
    school: str | None = Field(default=None, min_length=2, max_length=160)
    department: str | None = Field(default=None, min_length=2, max_length=160)
    supervisor_name: str | None = Field(default=None, max_length=120)


class ChapterResponse(BaseModel):
    id: str
    project_id: str
    number: int = Field(ge=1, le=5)
    title: str
    chapter_type: ChapterType
    status: ChapterStatus = "not_started"
    marked_ready_manually: bool = False
    current_version_id: str | None = None
    updated_at: datetime | None = None


class ChapterUpdate(BaseModel):
    title: str = Field(min_length=2, max_length=160)


class ChapterVersionResponse(BaseModel):
    id: str
    chapter_id: str
    version_no: int = Field(ge=1)
    original_filename: str
    file_type: FileType
    size_bytes: int = Field(gt=0)
    text_hash: str
    uploaded_at: datetime
    job_id: str | None = None


class ProjectResponse(BaseModel):
    id: str
    user_id: str
    topic: str
    school: str
    department: str
    supervisor_name: str = ""
    status: Literal["active", "completed", "archived"] = "active"
    chapters: list[ChapterResponse] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None
