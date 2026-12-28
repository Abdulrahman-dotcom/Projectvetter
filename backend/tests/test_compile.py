"""Task B tests: Full-project compiler (.docx/.pdf), mixed uploads, media/equations, security."""

import io

from docx import Document
from docx.oxml import parse_xml
from docx.shared import Inches
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas as rl_canvas

from app.main import app
from tests.conftest import make_auth_headers


def _make_chapter_pdf(text: str) -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf)
    c.drawString(72, 720, text)
    c.save()
    return buf.getvalue()


def _make_chapter_docx(
    text_paragraphs: list[str],
    *,
    include_table: bool = False,
    include_image: bool = False,
    include_equation: bool = False,
    heading: str | None = None,
) -> bytes:
    doc = Document()
    if heading:
        doc.add_heading(heading, level=1)
    for line in text_paragraphs:
        doc.add_paragraph(line)
    if include_table:
        doc.add_paragraph("Table 1.1: Experimental Measurements")
        tbl = doc.add_table(rows=2, cols=2)
        tbl.cell(0, 0).text = "Metric"
        tbl.cell(0, 1).text = "Value"
        tbl.cell(1, 0).text = "Efficiency"
        tbl.cell(1, 1).text = "94.2%"
    if include_image:
        doc.add_paragraph("Figure 1.1: System Block Diagram")
        img_buf = io.BytesIO()
        Image.new("RGB", (60, 40), "#1D4ED8").save(img_buf, format="PNG")
        img_buf.seek(0)
        doc.add_picture(img_buf, width=Inches(1.5))
    if include_equation:
        omml = (
            '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
            "<m:oMath><m:r><m:t>E=mc^2</m:t></m:r></m:oMath>"
            "</m:oMathPara>"
        )
        doc.element.body.append(parse_xml(omml))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _create_project_and_upload_five(
    client: TestClient,
    headers: dict[str, str],
    chapter_files: list[tuple[str, bytes, str]],
) -> dict[str, object]:
    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Solar Cold Storage for Rural Farmers",
            "school": "University of Ibadan",
            "department": "Agricultural Engineering",
            "supervisor_name": "Prof. A. Bello",
        },
    )
    assert proj.status_code == 201
    proj_data = proj.json()
    for ch, (fname, data, mime) in zip(proj_data["chapters"], chapter_files, strict=True):
        res = client.post(
            f"/api/v1/chapters/{ch['id']}/versions",
            headers=headers,
            files={"file": (fname, data, mime)},
        )
        assert res.status_code == 201, res.text
    return proj_data


def test_compile_five_docx_preserves_word_for_word_tables_images_equations_and_order() -> None:
    client = TestClient(app)
    headers_a = make_auth_headers("compile-user-a", "ada_compile@ui.edu.ng")
    headers_b = make_auth_headers("compile-user-b", "intruder@ui.edu.ng")

    docx_mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    unique_sentences = [
        "Verbatim sentence one from Chapter 1 introduction without any edits.",
        "Verbatim sentence two from Chapter 2 literature review with Adeyemi (2022).",
        "Verbatim sentence three from Chapter 3 methodology describing the 500 kg chamber.",
        "Verbatim sentence four from Chapter 4 results reporting 94.2% efficiency.",
        "Verbatim sentence five from Chapter 5 conclusion and recommendations.",
    ]
    files = [
        (
            "ch1.docx",
            _make_chapter_docx(
                [unique_sentences[0]],
                include_table=True,
                include_image=True,
                include_equation=True,
            ),
            docx_mime,
        ),
        (
            "ch2.docx",
            _make_chapter_docx([unique_sentences[1]], heading="CHAPTER TWO: REVIEW"),
            docx_mime,
        ),
        ("ch3.docx", _make_chapter_docx([unique_sentences[2]]), docx_mime),
        ("ch4.docx", _make_chapter_docx([unique_sentences[3]]), docx_mime),
        ("ch5.docx", _make_chapter_docx([unique_sentences[4]]), docx_mime),
    ]
    proj = _create_project_and_upload_five(client, headers_a, files)
    proj_id = str(proj["id"])

    # Save project details (leaving Dedication & Acknowledgements empty to test skipping).
    patch = client.patch(
        f"/api/v1/projects/{proj_id}",
        headers=headers_a,
        json={
            "student_full_name": "Adaeze Okafor",
            "matric_number": "210456",
            "faculty": "Technology",
            "degree": "B.Sc.",
            "submission_month": "October",
            "submission_year": "2026",
            "abstract": "This study designs and tests an off-grid solar cold room.",
            "dedication": "",
            "acknowledgements": "",
            "compile_template": "academic_2_0",
        },
    )
    assert patch.status_code == 200

    # Preview check.
    prev = client.get(f"/api/v1/projects/{proj_id}/compile/preview", headers=headers_a)
    assert prev.status_code == 200
    pdata = prev.json()
    assert pdata["has_all_five_chapters"] is True
    assert pdata["can_compile_docx"] is True
    assert pdata["can_compile_pdf"] is False
    assert pdata["pdf_disabled_reason"] == (
        "PDF export is coming soon. Download the Word version for now."
    )
    sec_map = {s["key"]: s["included"] for s in pdata["sections"]}
    assert sec_map["abstract"] is True
    assert sec_map["dedication"] is False
    assert sec_map["acknowledgements"] is False

    # PDF endpoint returns 501 honestly when LibreOffice is absent on the host.
    pdf_blocked = client.post(f"/api/v1/projects/{proj_id}/compile/pdf", headers=headers_a)
    assert pdf_blocked.status_code == 501
    assert "PDF export is coming soon" in pdf_blocked.json()["detail"]

    # Compile Word (.docx) — verify MISS then HIT cache.
    res1 = client.post(f"/api/v1/projects/{proj_id}/compile/docx", headers=headers_a)
    assert res1.status_code == 200
    assert res1.headers["x-compile-cache"] == "MISS"
    assert "ProjectVetter_" in res1.headers["content-disposition"]
    assert res1.headers["content-disposition"].endswith('.docx"')

    res2 = client.post(f"/api/v1/projects/{proj_id}/compile/docx", headers=headers_a)
    assert res2.status_code == 200
    assert res2.headers["x-compile-cache"] == "HIT"

    # Inspect compiled .docx content!
    compiled = Document(io.BytesIO(res1.content))
    full_text = "\n".join(p.text for p in compiled.paragraphs)
    xml_str = compiled.element.xml

    # 1. Exact wording preserved word-for-word for all 5 chapters.
    for sent in unique_sentences:
        assert sent in full_text

    # 2. Order check: Title -> Declaration -> Certification -> Abstract -> TOC -> Ch 1 -> Ch 5.
    idx_decl = full_text.index("DECLARATION")
    idx_cert = full_text.index("CERTIFICATION")
    idx_abs = full_text.index("ABSTRACT")
    idx_toc = full_text.index("TABLE OF CONTENTS")
    idx_ch1 = full_text.index("CHAPTER ONE")
    idx_ch5 = full_text.index("CHAPTER FIVE")
    assert idx_decl < idx_cert < idx_abs < idx_toc < idx_ch1 < idx_ch5

    # 3. Empty optional pages were skipped (no Dedication or Acknowledgements headings).
    assert "DEDICATION" not in full_text
    assert "ACKNOWLEDGEMENTS" not in full_text

    # 4. Roman front matter + Arabic body restarting at 1 + TOC field + table + image + equation.
    assert 'w:fmt="lowerRoman"' in xml_str
    assert 'w:fmt="decimal"' in xml_str
    assert 'w:start="1"' in xml_str
    assert 'TOC \\o "1-3"' in xml_str
    assert len(compiled.tables) >= 1
    assert compiled.tables[0].cell(1, 1).text == "94.2%"
    assert "E=mc^2" in xml_str
    assert any("image" in rel.reltype for rel in compiled.part.rels.values())

    # 5. Cross-user isolation: User B gets 404; unauthenticated gets 401.
    for method, path in (
        ("GET", f"/api/v1/projects/{proj_id}/compile/preview"),
        ("POST", f"/api/v1/projects/{proj_id}/compile/docx"),
        ("POST", f"/api/v1/projects/{proj_id}/compile/pdf"),
    ):
        r_b = client.request(method, path, headers=headers_b)
        assert r_b.status_code == 404
        r_anon = client.request(method, path)
        assert r_anon.status_code == 401


def test_compile_all_pdf_chapters_disables_word_and_merges_pdf() -> None:
    client = TestClient(app)
    headers = make_auth_headers("compile-pdf-1", "pdfonly@unilag.edu.ng")

    files = [
        ("ch1.pdf", _make_chapter_pdf("Chapter 1 Introduction exact PDF text."), "application/pdf"),
        ("ch2.pdf", _make_chapter_pdf("Chapter 2 Literature Review PDF text."), "application/pdf"),
        ("ch3.pdf", _make_chapter_pdf("Chapter 3 Methodology exact PDF text."), "application/pdf"),
        ("ch4.pdf", _make_chapter_pdf("Chapter 4 Results 94 percent."), "application/pdf"),
        ("ch5.pdf", _make_chapter_pdf("Chapter 5 Conclusion exact PDF text."), "application/pdf"),
    ]
    proj = _create_project_and_upload_five(client, headers, files)
    proj_id = str(proj["id"])

    prev = client.get(f"/api/v1/projects/{proj_id}/compile/preview", headers=headers).json()
    assert prev["can_compile_docx"] is False
    assert "Some chapters were uploaded as PDF" in prev["docx_disabled_reason"]
    assert prev["can_compile_pdf"] is True

    # Word endpoint rejects with clear message.
    word_res = client.post(f"/api/v1/projects/{proj_id}/compile/docx", headers=headers)
    assert word_res.status_code == 400
    assert "Some chapters were uploaded as PDF" in word_res.json()["detail"]

    # PDF endpoint merges front matter + all 5 chapter PDFs and stamps page numbers.
    pdf_res = client.post(f"/api/v1/projects/{proj_id}/compile/pdf", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    reader = PdfReader(io.BytesIO(pdf_res.content))
    # Front matter (Title, Declaration, Certification, TOC = 4 pages) + 5 chapter pages = 9 pages.
    assert len(reader.pages) >= 9
    all_pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "DECLARATION" in all_pdf_text
    assert "Chapter 3 Methodology exact PDF text." in all_pdf_text
