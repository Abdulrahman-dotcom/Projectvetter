from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.config import ChapterStatus, ChapterType, FileType


class SignatoryItem(BaseModel):
    name: str = Field(default="", max_length=120)
    role: str = Field(default="", max_length=120)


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
    student_full_name: str | None = Field(default=None, max_length=140)
    matric_number: str | None = Field(default=None, max_length=60)
    faculty: str | None = Field(default=None, max_length=160)
    degree: str | None = Field(default=None, max_length=80)
    submission_month: str | None = Field(default=None, max_length=30)
    submission_year: str | None = Field(default=None, max_length=10)
    dedication: str | None = Field(default=None, max_length=4000)
    acknowledgements: str | None = Field(default=None, max_length=6000)
    abstract: str | None = Field(default=None, max_length=6000)
    signatories: list[SignatoryItem] | None = Field(default=None, max_length=6)
    compile_template: Literal["academic_1_5", "academic_2_0"] | None = None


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
    student_full_name: str = ""
    matric_number: str = ""
    faculty: str = ""
    degree: str = "B.Sc."
    submission_month: str = ""
    submission_year: str = ""
    dedication: str = ""
    acknowledgements: str = ""
    abstract: str = ""
    signatories: list[SignatoryItem] = Field(default_factory=list)
    compile_template: Literal["academic_1_5", "academic_2_0"] = "academic_1_5"
    status: Literal["active", "completed", "archived"] = "active"
    chapters: list[ChapterResponse] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None
