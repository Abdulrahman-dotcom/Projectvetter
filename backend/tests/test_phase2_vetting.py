import io
from typing import Literal

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.jobs.queue import InMemoryJobQueue
from app.llm.fake import FakeLLMClient
from app.rubrics.loader import load_rubric
from app.services.parsing.docx_parser import parse_docx
from app.services.parsing.pdf_parser import parse_pdf
from app.services.vetting.engine import vet_parsed_chapter
from tests.conftest import make_auth_headers, make_valid_pdf


def make_rich_docx(include_citations: bool = True) -> bytes:
    doc = Document()
    doc.add_heading("Chapter 1: Introduction", level=1)
    doc.add_heading("1.1 Background to the Study", level=2)
    citation_a = " (Adeyemi, 2022)" if include_citations else ""
    citation_b = " (Okafor et al., 2023)" if include_citations else ""
    doc.add_paragraph(
        f"Reliable electricity supply remains a major constraint for small enterprises across "
        f"northern Nigeria{citation_a}. Solar microgrids have emerged as a practical decentralised "
        f"alternative that lowers operating diesel costs and improves daily uptime{citation_b}. "
        "This study investigates the technical and financial viability of community-scale solar "
        "microgrids for agro-processing clusters in Kano State."
    )
    doc.add_heading("1.2 Statement of the Problem", level=2)
    doc.add_paragraph(
        "Small-scale millers and cold-storage operators lose an estimated 30 percent of daily "
        "productive hours to grid outages and volatile petrol prices. Existing feasibility studies "
        "focus largely on residential estates and leave commercial daytime load profiles poorly "
        "characterised. Without empirical load data, local investors cannot size battery banks "
        "accurately or offer affordable tariffs to market associations."
    )
    doc.add_heading("1.3 Aim and Objectives", level=2)
    doc.add_paragraph(
        "The aim of this project is to design and evaluate a 25 kW solar-battery microgrid model "
        "tailored to small agro-processing businesses. Specifically, the study measures weekday "
        "demand profiles, simulates photovoltaic yield using meteorological records, and compares "
        "the levelised cost of energy against diesel generation over a ten-year horizon."
    )
    doc.add_paragraph("Figure 1: Daily commercial load profile across surveyed workshops")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Peak Load"
    table.cell(1, 1).text = "22.4 kW"

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_all_five_rubrics_load_and_sum_to_100() -> None:
    chapter_types: tuple[Literal["intro", "lit_review", "method", "results", "conclusion"], ...] = (
        "intro",
        "lit_review",
        "method",
        "results",
        "conclusion",
    )
    for ct in chapter_types:
        rubric = load_rubric(ct)
        assert sum(c.weight for c in rubric.criteria) == 100


def test_docx_parser_extracts_structure_tables_figures_and_citations() -> None:
    parsed = parse_docx(make_rich_docx(include_citations=True))
    assert parsed.word_count >= 150
    assert parsed.is_too_short is False
    assert len(parsed.headings) >= 3
    assert parsed.tables_count == 1
    assert len(parsed.figures) == 1
    assert len(parsed.citations) == 2


def test_pdf_parser_flags_short_or_empty_pdf_honestly() -> None:
    parsed = parse_pdf(make_valid_pdf())
    assert parsed.is_too_short is True
    assert parsed.warnings


@pytest.mark.anyio
async def test_vetting_engine_short_circuits_too_short_draft() -> None:
    parsed = parse_pdf(make_valid_pdf())
    result = await vet_parsed_chapter(
        llm=FakeLLMClient(),
        topic="Test Topic",
        department="CSC",
        chapter_title="Introduction",
        chapter_type="intro",
        parsed=parsed,
    )
    assert result.model == "honesty-guardrail"
    assert result.output.overall_score == 0
    assert result.tokens_in == 0


@pytest.mark.anyio
async def test_job_queue_idempotency_and_retries() -> None:
    queue = InMemoryJobQueue()
    j1 = await queue.enqueue(
        user_id="u1",
        job_type="vet_chapter",
        payload={"version_id": "v1"},
        idempotency_key="vet:v1",
        max_attempts=2,
    )
    j2 = await queue.enqueue(
        user_id="u1",
        job_type="vet_chapter",
        payload={"version_id": "v1"},
        idempotency_key="vet:v1",
        max_attempts=2,
    )
    assert j1.id == j2.id

    claimed = await queue.claim_next()
    assert claimed is not None and claimed.attempts == 1
    await queue.mark_failed(claimed.id, "temporary timeout")
    assert claimed.status == "pending"  # scheduled for retry

    # Force run_after to now for second attempt and fail permanently.
    claimed.run_after = claimed.created_at
    claimed2 = await queue.claim_next()
    assert claimed2 is not None and claimed2.attempts == 2
    await queue.mark_failed(claimed2.id, "still failing")
    assert claimed2.status == "failed"


def test_upload_triggers_vetting_report_cache_and_mark_ready(api: TestClient) -> None:
    headers_a = make_auth_headers("user-a", "a@unilag.edu.ng")
    headers_b = make_auth_headers("user-b", "b@unilag.edu.ng")

    proj = api.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "topic": "Solar Microgrids for Small Businesses in Kano",
            "school": "Bayero University Kano",
            "department": "Electrical Engineering",
        },
    ).json()
    ch1_id = proj["chapters"][0]["id"]

    # 1. Upload draft without citations -> scores below 75 -> needs_fixes.
    draft_bytes = make_rich_docx(include_citations=False)
    up1 = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers_a,
        files={"file": ("ch1-v1.docx", draft_bytes, "application/octet-stream")},
    )
    assert up1.status_code == 201
    job_id = up1.json()["job_id"]
    assert job_id

    job = api.get(f"/api/v1/jobs/{job_id}", headers=headers_a)
    assert job.status_code == 200
    assert job.json()["status"] == "completed"

    rep1 = api.get(f"/api/v1/chapters/{ch1_id}/report", headers=headers_a)
    assert rep1.status_code == 200
    body1 = rep1.json()
    assert body1["ready_score_threshold"] == 75
    assert body1["overall_score"] < 75
    assert body1["cached"] is False
    assert any(i["severity"] == "critical" for i in body1["issues"])

    # 2. Cross-user isolation: User B cannot read User A's report or job.
    assert api.get(f"/api/v1/chapters/{ch1_id}/report", headers=headers_b).status_code == 404
    assert api.get(f"/api/v1/jobs/{job_id}", headers=headers_b).status_code == 404

    # 3. Re-uploading identical content hits per-user cache.
    up2 = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers_a,
        files={"file": ("ch1-v2.docx", draft_bytes, "application/octet-stream")},
    )
    assert up2.status_code == 201
    rep2 = api.get(f"/api/v1/chapters/{ch1_id}/report", headers=headers_a).json()
    assert rep2["cached"] is True

    # 4. Manual mark-ready below threshold requires explicit acknowledgement.
    no_ack = api.post(
        f"/api/v1/chapters/{ch1_id}/mark-ready",
        headers=headers_a,
        json={"ready": True, "acknowledge_below_threshold": False},
    )
    assert no_ack.status_code == 400

    with_ack = api.post(
        f"/api/v1/chapters/{ch1_id}/mark-ready",
        headers=headers_a,
        json={"ready": True, "acknowledge_below_threshold": True},
    )
    assert with_ack.status_code == 200
    assert with_ack.json()["status"] == "ready"
    assert with_ack.json()["marked_ready_manually"] is True
