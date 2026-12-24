from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

CoachRole = Literal["user", "assistant"]


class CoachMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class CoachMessageResponse(BaseModel):
    id: str
    project_id: str
    chapter_id: str
    role: CoachRole
    content: str
    created_at: datetime


class CoachThreadResponse(BaseModel):
    chapter_id: str
    chapter_number: int
    chapter_title: str
    latest_score: int | None = None
    open_issues_count: int = 0
    suggested_prompts: list[str] = Field(default_factory=list)
    messages: list[CoachMessageResponse] = Field(default_factory=list)


class CoachReplyResponse(BaseModel):
    user_message: CoachMessageResponse
    assistant_message: CoachMessageResponse
