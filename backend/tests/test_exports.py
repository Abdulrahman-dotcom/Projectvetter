import io
import zipfile

from fastapi.testclient import TestClient

from tests.conftest import make_auth_headers
from tests.test_phase2_vetting import make_rich_docx


def _setup_project_with_chapter_report(api: TestClient, headers: dict[str, str]) -> tuple[str, str]:
    proj = api.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Solar Microgrids for Small Businesses in Kano",
            "school": "Bayero University Kano",
            "department": "Electrical Engineering",
            "supervisor_name": "Dr. Amina Bello",
        },
    ).json()
    ch1_id = proj["chapters"][0]["id"]
    up = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers=headers,
        files={
            "file": ("ch1.docx", make_rich_docx(include_citations=True), "application/octet-stream")
        },
    )
    assert up.status_code == 201
    return proj["id"], ch1_id


def test_project_and_chapter_exports_work_and_enforce_ownership(api: TestClient) -> None:
    headers_a = make_auth_headers("exp-user-a", "ada@unilag.edu.ng")
    headers_b = make_auth_headers("exp-user-b", "bode@unilag.edu.ng")

    proj_id, ch1_id = _setup_project_with_chapter_report(api, headers_a)

    # Readiness PDF
    r_pdf = api.get(f"/api/v1/projects/{proj_id}/export/readiness.pdf", headers=headers_a)
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF-")
    assert "ProjectVetter_ada_ReadinessReport_" in r_pdf.headers["content-disposition"]

    # Defense Slides PPTX (10-12 slides + cached on repeat download)
    r_pptx = api.get(f"/api/v1/projects/{proj_id}/export/slides.pptx", headers=headers_a)
    assert r_pptx.status_code == 200
    assert r_pptx.content.startswith(b"PK\x03\x04")
    assert r_pptx.headers["x-export-cache"] == "MISS"
    assert "ProjectVetter_ada_DefenseSlides_" in r_pptx.headers["content-disposition"]

    from pptx import Presentation

    prs = Presentation(io.BytesIO(r_pptx.content))
    assert 10 <= len(prs.slides) <= 12

    r_pptx_cached = api.get(f"/api/v1/projects/{proj_id}/export/slides.pptx", headers=headers_a)
    assert r_pptx_cached.status_code == 200
    assert r_pptx_cached.headers["x-export-cache"] == "HIT"
    assert r_pptx_cached.content == r_pptx.content

    # Mock Panel Questions PDF & DOCX
    q_pdf = api.get(f"/api/v1/projects/{proj_id}/export/questions.pdf", headers=headers_a)
    assert q_pdf.status_code == 200
    assert q_pdf.content.startswith(b"%PDF-")

    q_docx = api.get(f"/api/v1/projects/{proj_id}/export/questions.docx", headers=headers_a)
    assert q_docx.status_code == 200
    assert q_docx.content.startswith(b"PK\x03\x04")

    # Download All ZIP
    z_res = api.get(f"/api/v1/projects/{proj_id}/export/all.zip", headers=headers_a)
    assert z_res.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z_res.content)) as zf:
        names = zf.namelist()
        assert len(names) == 4
        assert any(n.endswith(".pdf") and "ReadinessReport" in n for n in names)
        assert any(n.endswith(".pptx") and "DefenseSlides" in n for n in names)
        assert any(n.endswith(".pdf") and "LikelyPanelQuestions" in n for n in names)
        assert any(n.endswith(".docx") and "LikelyPanelQuestions" in n for n in names)

    # Chapter report PDF & DOCX
    ch_pdf = api.get(f"/api/v1/chapters/{ch1_id}/export/report.pdf", headers=headers_a)
    assert ch_pdf.status_code == 200
    assert ch_pdf.content.startswith(b"%PDF-")

    ch_docx = api.get(f"/api/v1/chapters/{ch1_id}/export/report.docx", headers=headers_a)
    assert ch_docx.status_code == 200
    assert ch_docx.content.startswith(b"PK\x03\x04")

    # Ownership isolation: User B gets 404 on every export endpoint
    for path in [
        f"/api/v1/projects/{proj_id}/export/readiness.pdf",
        f"/api/v1/projects/{proj_id}/export/slides.pptx",
        f"/api/v1/projects/{proj_id}/export/questions.pdf",
        f"/api/v1/projects/{proj_id}/export/questions.docx",
        f"/api/v1/projects/{proj_id}/export/all.zip",
        f"/api/v1/chapters/{ch1_id}/export/report.pdf",
        f"/api/v1/chapters/{ch1_id}/export/report.docx",
    ]:
        assert api.get(path, headers=headers_b).status_code == 404
        assert api.get(path).status_code == 401
