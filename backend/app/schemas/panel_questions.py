"""Pydantic schemas for chapter-grounded likely defense panel questions."""

from typing import Literal

from pydantic import BaseModel, Field


class PanelQuestionItem(BaseModel):
    chapter_number: int = Field(ge=1, le=5)
    chapter_title: str = Field(min_length=1, max_length=160)
    theme: str = Field(min_length=1, max_length=80)
    question: str = Field(min_length=10, max_length=500)
    answer_hint: str = Field(
        min_length=10,
        max_length=240,
        description="One-line hint describing what a strong answer covers.",
    )


class PanelQuestionsLLMOutput(BaseModel):
    questions: list[PanelQuestionItem] = Field(min_length=5, max_length=20)


class PanelQuestionsResponse(BaseModel):
    project_id: str
    chapters_fingerprint: str
    status: Literal["ready", "not_generated"]
    cached: bool = False
    model: str = ""
    disclaimer: str = "Practice questions, not a prediction of what your panel will ask."
    daily_limit: int = 5
    generations_used_today: int = 0
    questions: list[PanelQuestionItem] = Field(default_factory=list)
    created_at: str | None = None
