"""Compare a newly vetted chapter version against its previous report."""

from app.schemas.vetting import (
    VersionComparison,
    VettingOutput,
    VettingReportResponse,
)


def _issue_key(category: str, severity: str) -> str:
    return f"{category.strip().lower()}::{severity.strip().lower()}"


def compare_reports(
    previous: VettingReportResponse,
    current: VettingOutput,
) -> VersionComparison:
    """Summarise what improved, what is still open, and any new issues."""
    prev_by_key = {
        _issue_key(i.category, i.severity): f"{i.category}: {i.explanation}"
        for i in previous.issues
    }
    curr_by_key = {
        _issue_key(i.category, i.severity): f"{i.category}: {i.explanation}" for i in current.issues
    }

    improved: list[str] = []
    still_open: list[str] = []
    new_issues: list[str] = []

    for key, label in prev_by_key.items():
        if key not in curr_by_key:
            improved.append(f"Resolved — {label}")
        else:
            still_open.append(label)

    for key, label in curr_by_key.items():
        if key not in prev_by_key:
            new_issues.append(label)

    # Also note rubric areas that improved by at least 5 points.
    prev_rubric = {r.key: r for r in previous.rubric_scores}
    for curr_r in current.rubric_scores:
        prev_r = prev_rubric.get(curr_r.key)
        if prev_r is not None and curr_r.score - prev_r.score >= 5:
            improved.append(f"{curr_r.label} improved from {prev_r.score}% to {curr_r.score}%")

    return VersionComparison(
        previous_version_no=previous.version_no,
        previous_score=previous.overall_score,
        score_delta=current.overall_score - previous.overall_score,
        improved=improved,
        still_open=still_open,
        new_issues=new_issues,
    )
