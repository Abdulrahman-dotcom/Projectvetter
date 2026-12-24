"""Load per-chapter vetting rubrics from YAML files."""

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, model_validator

from app.schemas.config import ChapterType

RUBRICS_DIR = Path(__file__).resolve().parent


class RubricCriterion(BaseModel):
    key: str
    label: str
    weight: int = Field(gt=0, le=100)
    guidance: str


class ChapterRubric(BaseModel):
    chapter_type: ChapterType
    title: str
    description: str
    criteria: list[RubricCriterion] = Field(min_length=1)

    @model_validator(mode="after")
    def _weights_sum_to_100(self) -> "ChapterRubric":
        total = sum(c.weight for c in self.criteria)
        if total != 100:
            raise ValueError(f"Rubric {self.chapter_type} weights sum to {total}, expected 100.")
        return self


@lru_cache
def load_rubric(chapter_type: ChapterType) -> ChapterRubric:
    path = RUBRICS_DIR / f"{chapter_type}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return ChapterRubric.model_validate(data)
