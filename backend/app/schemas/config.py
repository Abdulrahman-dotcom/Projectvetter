from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ChapterType = Literal["intro", "lit_review", "method", "results", "conclusion"]
ChapterStatus = Literal["not_started", "uploaded", "vetting", "needs_fixes", "ready"]
FileType = Literal["docx", "pdf"]


class ChapterDefault(BaseModel):
    number: int = Field(ge=1, le=5)
    chapter_type: ChapterType
    title: str


class PublicConfigResponse(BaseModel):
    ready_score_threshold: int = 75
    payments_enabled: bool = False
    formatting_enabled: bool = False
    free_period_ends_at: datetime | None = None
    max_upload_mb: int = 10
    default_chapter_titles: list[ChapterDefault]


DEFAULT_CHAPTERS: list[ChapterDefault] = [
    ChapterDefault(number=1, chapter_type="intro", title="Introduction"),
    ChapterDefault(number=2, chapter_type="lit_review", title="Literature Review"),
    ChapterDefault(number=3, chapter_type="method", title="Methodology"),
    ChapterDefault(number=4, chapter_type="results", title="Results and Discussion"),
    ChapterDefault(
        number=5, chapter_type="conclusion", title="Summary, Conclusion and Recommendations"
    ),
]
