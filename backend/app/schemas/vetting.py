from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

IssueSeverity = Literal["critical", "major", "minor"]
IssueStatus = Literal["open", "resolved", "superseded"]
JobStatus = Literal["pending", "running", "completed", "failed"]


class RubricScoreItem(BaseModel):
    key: str
    label: str
    score: int = Field(ge=0, le=100)
    weight: int = Field(gt=0, le=100)
    comment: str


class VettingIssueDraft(BaseModel):
    severity: IssueSeverity
    category: str
    location_hint: str = ""
    explanation: str
    suggested_fix: str


class VettingOutput(BaseModel):
    """Strict structured JSON schema required from every LLMClient."""

    overall_score: int = Field(ge=0, le=100)
    rubric_scores: list[RubricScoreItem] = Field(min_length=1)
    summary: str = Field(min_length=10)
    issues: list[VettingIssueDraft] = Field(default_factory=list)


class VettingIssueResponse(BaseModel):
    id: str
    report_id: str
    severity: IssueSeverity
    category: str
    location_hint: str = ""
    explanation: str
    suggested_fix: str
    status: IssueStatus = "open"


class VersionComparison(BaseModel):
    previous_version_no: int = Field(ge=1)
    previous_score: int = Field(ge=0, le=100)
    score_delta: int
    improved: list[str] = Field(default_factory=list)
    still_open: list[str] = Field(default_factory=list)
    new_issues: list[str] = Field(default_factory=list)


class VettingReportResponse(BaseModel):
    id: str
    chapter_version_id: str
    chapter_id: str
    version_no: int = 1
    overall_score: int = Field(ge=0, le=100)
    ready_score_threshold: int = 75
    rubric_scores: list[RubricScoreItem]
    summary: str
    issues: list[VettingIssueResponse]
    comparison: VersionComparison | None = None
    model: str
    prompt_version: str
    detail_level: Literal["full", "limited"] = "full"
    cached: bool = False
    created_at: datetime


class JobStatusResponse(BaseModel):
    id: str
    type: str
    status: JobStatus
    attempts: int
    last_error: str | None = None
    result: dict[str, str] | None = None
    created_at: datetime
    updated_at: datetime


class MarkReadyRequest(BaseModel):
    ready: bool = True
    acknowledge_below_threshold: bool = False
