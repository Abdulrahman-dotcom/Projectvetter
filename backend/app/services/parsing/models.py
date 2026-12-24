import hashlib
import re

from pydantic import BaseModel, Field

MIN_VETTABLE_WORDS = 80

_FIGURE_RE = re.compile(r"^(?:figure|fig\.?)\s+\d+[\w.: -]*$", re.IGNORECASE)
_APA_CITATION_RE = re.compile(
    r"\([A-Z][A-Za-z' -]+"
    r"(?:\s+(?:&|and)\s+[A-Z][A-Za-z' -]+|\s+et\s+al\.?)?"
    r",\s*(?:19|20)\d{2}[a-z]?(?:;\s*[^)]{3,80})?\)"
)
_NUMERIC_CITATION_RE = re.compile(r"\[\d+(?:\s*[-,]\s*\d+)*\]")
_NUMBERED_HEADING_RE = re.compile(
    r"^(?:chapter\s+\w+|\d+(?:\.\d+){0,2})\s+[A-Z].{2,100}$", re.IGNORECASE
)


class HeadingItem(BaseModel):
    level: int = Field(ge=1, le=6)
    text: str


class ParsedDocument(BaseModel):
    word_count: int = 0
    page_count: int | None = None
    headings: list[HeadingItem] = Field(default_factory=list)
    paragraphs: list[str] = Field(default_factory=list)
    tables_count: int = 0
    figures: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    raw_text: str = ""
    extracted_text_hash: str = ""
    is_too_short: bool = False
    is_likely_scanned: bool = False
    warnings: list[str] = Field(default_factory=list)


def extract_citations(text: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for pattern in (_APA_CITATION_RE, _NUMERIC_CITATION_RE):
        for match in pattern.findall(text):
            cleaned = match.strip()
            if cleaned not in seen:
                seen.add(cleaned)
                found.append(cleaned)
    return found


def extract_figure_captions(paragraphs: list[str]) -> list[str]:
    return [p for p in paragraphs if _FIGURE_RE.match(p.strip())]


def detect_heading_level(line: str) -> int | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 110 or stripped.endswith("."):
        return None
    if re.match(r"^chapter\s+\w+", stripped, re.IGNORECASE):
        return 1
    if re.match(r"^\d+\.\d+\.\d+\s+", stripped):
        return 3
    if re.match(r"^\d+\.\d+\s+", stripped):
        return 2
    if _NUMBERED_HEADING_RE.match(stripped):
        return 2
    return None


def compute_text_hash(text: str) -> str:
    normalised = re.sub(r"\s+", " ", text).strip().lower()
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()
