"""Deterministic, rule-based citation audit (never fabricates sources).

Checks:
- In-text citations (Author, YYYY) vs References / Bibliography list
- Missing years or uncited references when a References section is present
- Alphabetical ordering of reference entries
"""

import re
from dataclasses import dataclass, field

from app.schemas.vetting import VettingIssueDraft

_PAREN_GROUP_RE = re.compile(r"\(([^()]+)\)")
_CITATION_ITEM_RE = re.compile(
    r"^\s*([A-Z][A-Za-z'-]+(?:\s+(?:&|and)\s+[A-Z][A-Za-z'-]+|\s+et\s+al\.)?),\s*((?:19|20)\d{2}[a-z]?)\s*$"
)
_REF_HEADER_RE = re.compile(r"^(?:references|bibliography|works\s+cited)\s*$", re.IGNORECASE)
_REF_YEAR_RE = re.compile(r"\((?:19|20)\d{2}[a-z]?\)")
_REF_LEAD_SURNAME_RE = re.compile(r"^([A-Z][A-Za-z'-]+)\s*,")


@dataclass(frozen=True)
class CitationAuditResult:
    in_text_keys: set[tuple[str, str]] = field(default_factory=set)
    reference_keys: set[tuple[str, str]] = field(default_factory=set)
    has_references_section: bool = False
    missing_from_references: list[str] = field(default_factory=list)
    uncited_references: list[str] = field(default_factory=list)
    out_of_order_references: bool = False
    missing_year_references: int = 0


def audit_citations(raw_text: str) -> CitationAuditResult:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    ref_idx: int | None = None
    for idx, line in enumerate(lines):
        if _REF_HEADER_RE.match(line):
            ref_idx = idx
            break

    body_text = "\n".join(lines[:ref_idx]) if ref_idx is not None else raw_text
    ref_lines = lines[ref_idx + 1 :] if ref_idx is not None else []

    in_text_keys: set[tuple[str, str]] = set()
    in_text_labels: dict[tuple[str, str], str] = {}
    for group in _PAREN_GROUP_RE.finditer(body_text):
        for part in group.group(1).split(";"):
            match = _CITATION_ITEM_RE.match(part)
            if not match:
                continue
            lead = match.group(1).split()[0].lower().strip(".,")
            year = match.group(2).lower()
            key = (lead, year)
            in_text_keys.add(key)
            in_text_labels[key] = f"{match.group(1)}, {match.group(2)}"

    if ref_idx is None or not ref_lines:
        return CitationAuditResult(
            in_text_keys=in_text_keys,
            has_references_section=False,
        )

    reference_keys: set[tuple[str, str]] = set()
    ref_labels: dict[tuple[str, str], str] = {}
    surnames_in_order: list[str] = []
    missing_year_count = 0

    for entry in ref_lines:
        surname_m = _REF_LEAD_SURNAME_RE.match(entry)
        if not surname_m:
            continue
        surname = surname_m.group(1).lower()
        surnames_in_order.append(surname)
        year_m = _REF_YEAR_RE.search(entry)
        if not year_m:
            missing_year_count += 1
            continue
        year = year_m.group(0).strip("()").lower()
        key = (surname, year)
        reference_keys.add(key)
        ref_labels[key] = f"{surname_m.group(1)} ({year})"

    missing_from_refs = [
        in_text_labels[k] for k in sorted(in_text_keys - reference_keys)
    ]
    uncited_refs = [
        ref_labels[k] for k in sorted(reference_keys - in_text_keys)
    ]
    out_of_order = (
        len(surnames_in_order) >= 2
        and surnames_in_order != sorted(surnames_in_order)
    )

    return CitationAuditResult(
        in_text_keys=in_text_keys,
        reference_keys=reference_keys,
        has_references_section=True,
        missing_from_references=missing_from_refs,
        uncited_references=uncited_refs,
        out_of_order_references=out_of_order,
        missing_year_references=missing_year_count,
    )


def citation_audit_issues(raw_text: str) -> list[VettingIssueDraft]:
    audit = audit_citations(raw_text)
    if not audit.has_references_section:
        return []

    issues: list[VettingIssueDraft] = []
    if audit.missing_from_references:
        sample = ", ".join(audit.missing_from_references[:4])
        issues.append(
            VettingIssueDraft(
                severity="major",
                category="Citation Audit: Missing Reference",
                location_hint="References section",
                explanation=(
                    f"{len(audit.missing_from_references)} in-text citation(s) were not found "
                    f"in your References list (e.g. {sample})."
                ),
                suggested_fix=(
                    "Add a matching full entry in your References list for every source cited "
                    "in the body text, or verify the author spelling and year match exactly."
                ),
            )
        )
    if audit.uncited_references:
        sample = ", ".join(audit.uncited_references[:4])
        issues.append(
            VettingIssueDraft(
                severity="minor",
                category="Citation Audit: Uncited Reference",
                location_hint="References section",
                explanation=(
                    f"{len(audit.uncited_references)} reference entry(ies) do not appear as "
                    f"in-text citations in this chapter (e.g. {sample})."
                ),
                suggested_fix=(
                    "Either cite each listed reference in the relevant paragraph or remove "
                    "entries you did not directly use in your text."
                ),
            )
        )
    if audit.missing_year_references > 0:
        issues.append(
            VettingIssueDraft(
                severity="minor",
                category="Citation Audit: Missing Year",
                location_hint="References section",
                explanation=(
                    f"{audit.missing_year_references} reference entry(ies) appear to be missing "
                    "a publication year in parentheses."
                ),
                suggested_fix=(
                    "Include the publication year in parentheses after the author name(s), "
                    "e.g. Adeyemi, T. (2022), or use (n.d.) if no date exists."
                ),
            )
        )
    if audit.out_of_order_references:
        issues.append(
            VettingIssueDraft(
                severity="minor",
                category="Citation Audit: Alphabetical Order",
                location_hint="References section",
                explanation=(
                    "Your References list does not appear to be sorted alphabetically by "
                    "first author surname."
                ),
                suggested_fix=(
                    "Sort all entries in your References section A–Z by the first author's "
                    "surname to match APA/Harvard academic formatting."
                ),
            )
        )
    return issues
