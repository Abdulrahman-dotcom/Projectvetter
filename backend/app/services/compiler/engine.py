"""Full-project compiler: merges Chapters 1-5 + front matter into Word (.docx) or PDF.

Word merging uses python-docx + lxml direct OOXML cloning (preserving student text
word-for-word, tables, embedded images via relationship/media remapping, hyperlinks,
and Word OMML equations without depending on unmaintained docxcompose).
Adapted from Formatly's OOXML field and Roman/Arabic section numbering patterns.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess  # noqa: S404
import tempfile
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

from app.schemas.project import ChapterResponse, ProjectResponse, SignatoryItem
from app.services.compiler.templates import CompileTemplate, get_compile_template
from app.services.exports import safe_filename_part

_CHAPTER_WORDS = {1: "ONE", 2: "TWO", 3: "THREE", 4: "FOUR", 5: "FIVE"}
_CHAPTER_HEADING_RE = re.compile(r"^\s*chapter\s+(?:[1-5]|one|two|three|four|five)\b", re.I)
_TABLE_CAPTION_RE = re.compile(r"^\s*table\s+\d+(?:\.\d+)*\s*[:.\-–—]?\s*.+", re.I)
_FIGURE_CAPTION_RE = re.compile(r"^\s*(?:figure|fig\.?)\s+\d+(?:\.\d+)*\s*[:.\-–—]?\s*.+", re.I)
_REFERENCES_HEADING_RE = re.compile(r"^\s*(?:references|bibliography|works\s+cited)\s*$", re.I)

_ROMAN_VALS = (
    (1000, "m"),
    (900, "cm"),
    (500, "d"),
    (400, "cd"),
    (100, "c"),
    (90, "xc"),
    (50, "l"),
    (40, "xl"),
    (10, "x"),
    (9, "ix"),
    (5, "v"),
    (4, "iv"),
    (1, "i"),
)

_R_REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_R_EMBED_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
_R_LINK_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}link"


@dataclass
class ChapterInput:
    chapter: ChapterResponse
    file_type: str  # "docx" or "pdf"
    content: bytes
    filename: str


def to_roman(num: int) -> str:
    n = max(1, num)
    parts: list[str] = []
    for val, sym in _ROMAN_VALS:
        while n >= val:
            parts.append(sym)
            n -= val
    return "".join(parts)


def build_compile_filename(username: str | None, topic: str, ext: str) -> str:
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    user_part = safe_filename_part(username, "student")
    short_title = safe_filename_part("_".join(topic.split()[:4]), "Project")
    return f"ProjectVetter_{user_part}_{short_title}_{today}.{ext}"


def libreoffice_available() -> bool:
    return shutil.which("soffice") is not None or shutil.which("libreoffice") is not None


def _configure_section(section: Any, tpl: CompileTemplate) -> None:
    section.left_margin = Inches(tpl.margin_left_in)
    section.right_margin = Inches(tpl.margin_right_in)
    section.top_margin = Inches(tpl.margin_top_in)
    section.bottom_margin = Inches(tpl.margin_bottom_in)


def _set_section_page_number_format(section: Any, *, fmt: str, start: int | None = None) -> None:
    sect_pr = section._sectPr
    for existing in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(existing)
    pg_num = OxmlElement("w:pgNumType")
    pg_num.set(qn("w:fmt"), fmt)
    if start is not None:
        pg_num.set(qn("w:start"), str(start))
    sect_pr.append(pg_num)


def _add_page_number_footer(
    section: Any, tpl: CompileTemplate, *, suppress_first: bool = False
) -> None:
    section.different_first_page_header_footer = suppress_first
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.font.name = tpl.font_name
    run.font.size = Pt(tpl.font_size_pt)

    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def _enable_update_fields_on_open(doc: Any) -> None:
    """Tell Word to automatically refresh TOC / List of Tables / List of Figures on open."""
    settings = doc.settings.element
    for existing in settings.findall(qn("w:updateFields")):
        settings.remove(existing)
    el = OxmlElement("w:updateFields")
    el.set(qn("w:val"), "true")
    settings.append(el)


def _add_word_field_block(
    doc: Any,
    instruction: str,
    fallback_lines: list[str],
    tpl: CompileTemplate,
) -> None:
    """Insert a real Word field (TOC / List of Tables / Figures) with pre-populated lines."""
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = tpl.line_spacing

    r_begin = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    r_begin._r.append(fld_begin)

    r_instr = p.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    r_instr._r.append(instr)

    r_sep = p.add_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r_sep._r.append(fld_sep)

    # Pre-populated visible entries so the TOC is never blank on first open.
    for idx, line in enumerate(fallback_lines):
        if idx > 0:
            p.add_run().add_break()
        r_text = p.add_run(line)
        r_text.font.name = tpl.font_name
        r_text.font.size = Pt(tpl.font_size_pt)

    r_end = p.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r_end._r.append(fld_end)


def _add_centered_heading(doc: Any, text: str, tpl: CompileTemplate, *, level: int = 1) -> None:
    p = doc.add_heading(text.upper(), level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = tpl.line_spacing
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(12)
    for run in p.runs:
        run.font.name = tpl.font_name
        run.font.size = Pt(tpl.font_size_pt)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0, 0, 0)


def _add_body_paragraphs(doc: Any, raw_text: str, tpl: CompileTemplate) -> None:
    for block in re.split(r"\n\s*\n", raw_text.strip()):
        cleaned = block.strip()
        if not cleaned:
            continue
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = tpl.line_spacing
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(cleaned)
        r.font.name = tpl.font_name
        r.font.size = Pt(tpl.font_size_pt)


def _scan_docx_metadata(content: bytes) -> tuple[list[str], list[str], list[str], bool, bool]:
    """Scan a .docx chapter for subheadings, table/figure captions, chapter heading, and refs."""
    src = Document(io.BytesIO(content))
    headings: list[str] = []
    tables: list[str] = []
    figures: list[str] = []
    has_chapter_heading = False
    has_references = False

    non_empty_seen = 0
    for p in src.paragraphs:
        txt = " ".join(p.text.split())
        if not txt:
            continue
        non_empty_seen += 1
        if non_empty_seen <= 3 and _CHAPTER_HEADING_RE.match(txt):
            has_chapter_heading = True
        if _REFERENCES_HEADING_RE.match(txt):
            has_references = True
        if _TABLE_CAPTION_RE.match(txt):
            tables.append(txt[:110])
        elif _FIGURE_CAPTION_RE.match(txt):
            figures.append(txt[:110])
        else:
            style_name = (p.style.name if p.style else "").lower()
            if style_name.startswith("heading"):
                if not _CHAPTER_HEADING_RE.match(txt):
                    headings.append(txt[:90])
    return headings, tables, figures, has_chapter_heading, has_references


def _clone_docx_body_preserving_media(target_doc: Any, source_bytes: bytes) -> None:
    """Append paragraphs, tables, images, hyperlinks, and equations from source_bytes verbatim."""
    src_doc = Document(io.BytesIO(source_bytes))
    rel_map: dict[str, str] = {}

    for rel_id, rel in src_doc.part.rels.items():
        if rel.is_external:
            new_id = target_doc.part.relate_to(rel.target_ref, rel.reltype, is_external=True)
            rel_map[rel_id] = new_id
        elif "image" in rel.reltype:
            img_blob = rel.target_part.blob
            new_id, _ = target_doc.part.get_or_add_image(io.BytesIO(img_blob))
            rel_map[rel_id] = new_id

    target_body = target_doc.element.body
    insert_pos = len(target_body)
    # Keep final sectPr at the end of target_body.
    if insert_pos > 0 and target_body[insert_pos - 1].tag == qn("w:sectPr"):
        insert_pos -= 1

    for child in src_doc.element.body:
        if child.tag == qn("w:sectPr"):
            continue
        cloned = deepcopy(child)
        # Remap relationship IDs on drawings, images, and hyperlinks.
        for el in cloned.iter():
            for attr in (_R_EMBED_ID, _R_LINK_ID, _R_REL_ID):
                old_val = el.get(attr)
                if old_val and old_val in rel_map:
                    el.set(attr, rel_map[old_val])
        target_body.insert(insert_pos, cloned)
        insert_pos += 1


def _default_signatories(project: ProjectResponse) -> list[SignatoryItem]:
    if project.signatories:
        return [s for s in project.signatories if s.name.strip() or s.role.strip()]
    return [
        SignatoryItem(
            name=project.supervisor_name or "Project Supervisor", role="Project Supervisor"
        ),
        SignatoryItem(name="Head of Department", role=f"Head of Department, {project.department}"),
    ]


def compile_project_docx(
    *,
    project: ProjectResponse,
    chapters: list[ChapterInput],
    is_draft: bool = False,
    template_id: str | None = None,
    appendix_bytes: bytes | None = None,
) -> bytes:
    """Compile front matter + Chapters 1-5 (.docx) + optional appendix into one .docx file."""
    tpl = get_compile_template(template_id or project.compile_template)
    ordered = sorted(chapters, key=lambda c: c.chapter.number)

    # Pre-scan chapter metadata for pre-populated TOC, List of Tables, List of Figures.
    toc_lines: list[str] = ["Declaration", "Certification"]
    if project.dedication.strip():
        toc_lines.append("Dedication")
    if project.acknowledgements.strip():
        toc_lines.append("Acknowledgements")
    if project.abstract.strip():
        toc_lines.append("Abstract")
    toc_lines.append("Table of Contents")

    all_tables: list[str] = []
    all_figures: list[str] = []
    chapter_has_heading: dict[int, bool] = {}
    any_references = False

    for ch_in in ordered:
        headings, tables, figures, has_h, has_ref = _scan_docx_metadata(ch_in.content)
        chapter_has_heading[ch_in.chapter.number] = has_h
        any_references = any_references or has_ref
        all_tables.extend(tables)
        all_figures.extend(figures)
        ch_word = _CHAPTER_WORDS.get(ch_in.chapter.number, str(ch_in.chapter.number))
        toc_lines.append(f"CHAPTER {ch_word}: {ch_in.chapter.title.upper()}")
        for sub in headings[:8]:
            toc_lines.append(f"    {sub}")

    if all_tables:
        toc_lines.insert(toc_lines.index("Table of Contents") + 1, "List of Tables")
    if all_figures:
        insert_after = "List of Tables" if all_tables else "Table of Contents"
        toc_lines.insert(toc_lines.index(insert_after) + 1, "List of Figures")
    if any_references:
        toc_lines.append("References")
    if appendix_bytes:
        toc_lines.append("Appendices")

    doc: Any = Document()
    normal = doc.styles["Normal"]
    normal.font.name = tpl.font_name
    normal.font.size = Pt(tpl.font_size_pt)
    normal.paragraph_format.line_spacing = tpl.line_spacing
    _enable_update_fields_on_open(doc)

    # Section 1: Front Matter (Roman numerals i, ii, iii; cover page unnumbered)
    front_sec = doc.sections[0]
    _configure_section(front_sec, tpl)
    _set_section_page_number_format(front_sec, fmt=tpl.front_matter_numbering, start=1)
    _add_page_number_footer(front_sec, tpl, suppress_first=True)

    # 1. Title Page
    if is_draft:
        draft_p = doc.add_paragraph()
        draft_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        dr = draft_p.add_run("DRAFT — OPEN REVIEW NOTES REMAIN")
        dr.bold = True
        dr.font.name = tpl.font_name
        dr.font.size = Pt(12)
        dr.font.color.rgb = RGBColor(185, 28, 28)

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_before = Pt(36)
    title_p.paragraph_format.space_after = Pt(24)
    title_p.paragraph_format.line_spacing = tpl.line_spacing
    tr = title_p.add_run(project.topic.upper())
    tr.bold = True
    tr.font.name = tpl.font_name
    tr.font.size = Pt(14)

    by_p = doc.add_paragraph()
    by_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    by_p.paragraph_format.space_after = Pt(18)
    by_r = by_p.add_run("BY")
    by_r.bold = True
    by_r.font.name = tpl.font_name
    by_r.font.size = Pt(tpl.font_size_pt)

    student_name = project.student_full_name.strip() or "[STUDENT FULL NAME]"
    matric = project.matric_number.strip() or "[MATRICULATION NUMBER]"
    id_p = doc.add_paragraph()
    id_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    id_p.paragraph_format.space_after = Pt(28)
    id_r = id_p.add_run(f"{student_name.upper()}\n{matric.upper()}")
    id_r.bold = True
    id_r.font.name = tpl.font_name
    id_r.font.size = Pt(tpl.font_size_pt)

    degree = project.degree.strip() or "B.Sc."
    dept = project.department.strip() or "[DEPARTMENT]"
    faculty = project.faculty.strip()
    school = project.school.strip() or "[INSTITUTION]"
    fac_line = f"FACULTY OF {faculty.upper()},\n" if faculty else ""
    stmt_p = doc.add_paragraph()
    stmt_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    stmt_p.paragraph_format.line_spacing = tpl.line_spacing
    stmt_p.paragraph_format.space_after = Pt(36)
    sr = stmt_p.add_run(
        f"A PROJECT REPORT SUBMITTED TO THE DEPARTMENT OF {dept.upper()},\n"
        f"{fac_line}"
        f"{school.upper()}\n\n"
        f"IN PARTIAL FULFILMENT OF THE REQUIREMENTS FOR THE AWARD OF\n"
        f"{degree.upper()} IN {dept.upper()}"
    )
    sr.font.name = tpl.font_name
    sr.font.size = Pt(tpl.font_size_pt)

    date_str = (
        " ".join(
            p
            for p in [project.submission_month.strip().upper(), project.submission_year.strip()]
            if p
        )
        or datetime.now(UTC).strftime("%B %Y").upper()
    )
    date_p = doc.add_paragraph()
    date_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    date_r = date_p.add_run(date_str)
    date_r.bold = True
    date_r.font.name = tpl.font_name
    date_r.font.size = Pt(tpl.font_size_pt)

    # 2. Declaration Page
    doc.add_page_break()
    _add_centered_heading(doc, "Declaration", tpl, level=1)
    _add_body_paragraphs(
        doc,
        f"I, {student_name} ({matric}), hereby declare that this project report titled "
        f'"{project.topic}" is the result of my own original work carried out in the '
        f"Department of {dept}, {school}, under the supervision of "
        f"{project.supervisor_name.strip() or 'my project supervisor'}. All sources of "
        f"information have been duly acknowledged by means of references.",
        tpl,
    )
    sig_decl = doc.add_paragraph()
    sig_decl.paragraph_format.space_before = Pt(36)
    sig_decl.add_run("____________________________________          ____________________\n")
    sig_decl.add_run(f"{student_name} (Student Signature)                  Date")

    # 3. Certification Page
    doc.add_page_break()
    _add_centered_heading(doc, "Certification", tpl, level=1)
    _add_body_paragraphs(
        doc,
        f'This is to certify that this project report titled "{project.topic}" was carried out '
        f"by {student_name} ({matric}) in the Department of {dept}, {school}, and has been "
        f"approved as meeting part of the requirements for the award of {degree}.",
        tpl,
    )
    for sig in _default_signatories(project):
        sp = doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(28)
        sp.paragraph_format.line_spacing = tpl.line_spacing
        r1 = sp.add_run("____________________________________          ____________________\n")
        r1.font.name = tpl.font_name
        r1.font.size = Pt(tpl.font_size_pt)
        r2 = sp.add_run(f"{sig.name or 'Name'}\n{sig.role or 'Role'} (Signature & Date)")
        r2.font.name = tpl.font_name
        r2.font.size = Pt(tpl.font_size_pt)

    # 4. Dedication (skip if empty)
    if project.dedication.strip():
        doc.add_page_break()
        _add_centered_heading(doc, "Dedication", tpl, level=1)
        _add_body_paragraphs(doc, project.dedication, tpl)

    # 5. Acknowledgements (skip if empty)
    if project.acknowledgements.strip():
        doc.add_page_break()
        _add_centered_heading(doc, "Acknowledgements", tpl, level=1)
        _add_body_paragraphs(doc, project.acknowledgements, tpl)

    # 6. Abstract (skip if empty)
    if project.abstract.strip():
        doc.add_page_break()
        _add_centered_heading(doc, "Abstract", tpl, level=1)
        _add_body_paragraphs(doc, project.abstract, tpl)

    # 7. Table of Contents
    doc.add_page_break()
    _add_centered_heading(doc, "Table of Contents", tpl, level=1)
    _add_word_field_block(doc, 'TOC \\o "1-3" \\h \\z \\u', toc_lines, tpl)

    # 8. List of Tables (only when tables exist)
    if all_tables:
        doc.add_page_break()
        _add_centered_heading(doc, "List of Tables", tpl, level=1)
        _add_word_field_block(doc, 'TOC \\h \\z \\c "Table"', all_tables, tpl)

    # 9. List of Figures (only when figures exist)
    if all_figures:
        doc.add_page_break()
        _add_centered_heading(doc, "List of Figures", tpl, level=1)
        _add_word_field_block(doc, 'TOC \\h \\z \\c "Figure"', all_figures, tpl)

    # Section 2: Main Body (Arabic numbering restarting at 1)
    body_sec = doc.add_section(WD_SECTION.NEW_PAGE)
    _configure_section(body_sec, tpl)
    _set_section_page_number_format(body_sec, fmt=tpl.body_numbering, start=1)
    _add_page_number_footer(body_sec, tpl, suppress_first=False)

    # 10. Chapters 1-5 (each starting on a new page, student wording preserved verbatim)
    for idx, ch_in in enumerate(ordered):
        if idx > 0:
            doc.add_page_break()
        if not chapter_has_heading.get(ch_in.chapter.number, False):
            ch_word = _CHAPTER_WORDS.get(ch_in.chapter.number, str(ch_in.chapter.number))
            _add_centered_heading(doc, f"CHAPTER {ch_word}: {ch_in.chapter.title}", tpl, level=1)
        _clone_docx_body_preserving_media(doc, ch_in.content)

    # 11. Optional Appendices (skip if none provided)
    if appendix_bytes:
        doc.add_page_break()
        _add_centered_heading(doc, "Appendices", tpl, level=1)
        _clone_docx_body_preserving_media(doc, appendix_bytes)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _convert_docx_bytes_to_pdf_libreoffice(docx_bytes: bytes) -> bytes | None:
    """Convert .docx to PDF via headless LibreOffice when installed on the host."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    with tempfile.TemporaryDirectory(prefix="pv-compile-") as tmpdir:
        tmp_path = Path(tmpdir)
        src_file = tmp_path / "compiled.docx"
        src_file.write_bytes(docx_bytes)
        proc = subprocess.run(  # noqa: S603
            [
                soffice,
                "--headless",
                "--nologo",
                "--nofirststartwizard",
                "--convert-to",
                "pdf",
                "--outdir",
                str(tmp_path),
                str(src_file),
            ],
            capture_output=True,
            timeout=90,
            check=False,
        )
        pdf_file = tmp_path / "compiled.pdf"
        if proc.returncode == 0 and pdf_file.exists():
            return pdf_file.read_bytes()
    return None


def _build_front_matter_pdf(
    *,
    project: ProjectResponse,
    chapters: list[ChapterInput],
    is_draft: bool,
    tpl: CompileTemplate,
) -> bytes:
    """Build front matter pages (Title, Declaration, Certification, optional pages, TOC) as PDF."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=tpl.margin_left_in * inch,
        rightMargin=tpl.margin_right_in * inch,
        topMargin=tpl.margin_top_in * inch,
        bottomMargin=tpl.margin_bottom_in * inch,
        title=project.topic,
    )
    leading = tpl.font_size_pt * tpl.line_spacing
    center_bold = ParagraphStyle(
        "PVCenterBold",
        fontName="Times-Bold",
        fontSize=12,
        leading=leading,
        alignment=1,
        spaceAfter=10,
    )
    title_style = ParagraphStyle(
        "PVCoverTitle",
        fontName="Times-Bold",
        fontSize=14,
        leading=21,
        alignment=1,
        spaceBefore=32,
        spaceAfter=20,
    )
    body_style = ParagraphStyle(
        "PVJustify",
        fontName="Times-Roman",
        fontSize=12,
        leading=leading,
        alignment=4,
        spaceAfter=8,
    )
    draft_style = ParagraphStyle(
        "PVDraft",
        fontName="Times-Bold",
        fontSize=12,
        leading=16,
        alignment=1,
        textColor=colors.HexColor("#B91C1C"),
        spaceAfter=12,
    )

    student_name = project.student_full_name.strip() or "[STUDENT FULL NAME]"
    matric = project.matric_number.strip() or "[MATRICULATION NUMBER]"
    degree = project.degree.strip() or "B.Sc."
    dept = project.department.strip() or "[DEPARTMENT]"
    faculty = project.faculty.strip()
    school = project.school.strip() or "[INSTITUTION]"
    date_str = (
        " ".join(
            p
            for p in [project.submission_month.strip().upper(), project.submission_year.strip()]
            if p
        )
        or datetime.now(UTC).strftime("%B %Y").upper()
    )

    story: list[Any] = []
    if is_draft:
        story.append(Paragraph("DRAFT — OPEN REVIEW NOTES REMAIN", draft_style))
    story.append(Paragraph(escape(project.topic.upper()), title_style))
    story.append(Paragraph("BY", center_bold))
    story.append(
        Paragraph(f"{escape(student_name.upper())}<br/>{escape(matric.upper())}", center_bold)
    )
    story.append(Spacer(1, 24))
    fac_html = f"FACULTY OF {escape(faculty.upper())},<br/>" if faculty else ""
    story.append(
        Paragraph(
            f"A PROJECT REPORT SUBMITTED TO THE DEPARTMENT OF {escape(dept.upper())},<br/>"
            f"{fac_html}{escape(school.upper())}<br/><br/>"
            f"IN PARTIAL FULFILMENT OF THE REQUIREMENTS FOR THE AWARD OF<br/>"
            f"{escape(degree.upper())} IN {escape(dept.upper())}",
            center_bold,
        )
    )
    story.append(Spacer(1, 36))
    story.append(Paragraph(escape(date_str), center_bold))

    # Declaration
    story.append(PageBreak())
    story.append(Paragraph("DECLARATION", center_bold))
    story.append(
        Paragraph(
            escape(
                f"I, {student_name} ({matric}), hereby declare that this project report titled "
                f'"{project.topic}" is the result of my own original work carried out in the '
                f"Department of {dept}, {school}."
            ),
            body_style,
        )
    )
    story.append(Spacer(1, 36))
    story.append(
        Paragraph("____________________________________  ____________________", body_style)
    )
    story.append(Paragraph(escape(f"{student_name} (Signature & Date)"), body_style))

    # Certification
    story.append(PageBreak())
    story.append(Paragraph("CERTIFICATION", center_bold))
    story.append(
        Paragraph(
            escape(
                f'This is to certify that this project report titled "{project.topic}" was '
                f"carried out by {student_name} ({matric}) in the Department of {dept}, {school}."
            ),
            body_style,
        )
    )
    for sig in _default_signatories(project):
        story.append(Spacer(1, 24))
        story.append(
            Paragraph("____________________________________  ____________________", body_style)
        )
        story.append(Paragraph(escape(f"{sig.name} — {sig.role}"), body_style))

    # Optional sections (skipped if empty)
    for heading, value in (
        ("DEDICATION", project.dedication),
        ("ACKNOWLEDGEMENTS", project.acknowledgements),
        ("ABSTRACT", project.abstract),
    ):
        if value.strip():
            story.append(PageBreak())
            story.append(Paragraph(heading, center_bold))
            for block in re.split(r"\n\s*\n", value.strip()):
                if block.strip():
                    story.append(Paragraph(escape(block.strip()), body_style))

    # Table of Contents
    story.append(PageBreak())
    story.append(Paragraph("TABLE OF CONTENTS", center_bold))
    for ch_in in sorted(chapters, key=lambda c: c.chapter.number):
        ch_word = _CHAPTER_WORDS.get(ch_in.chapter.number, str(ch_in.chapter.number))
        story.append(
            Paragraph(
                escape(f"CHAPTER {ch_word}: {ch_in.chapter.title.upper()}"),
                body_style,
            )
        )

    doc.build(story)
    return buf.getvalue()


def _render_docx_chapter_to_pdf_fallback(ch_in: ChapterInput, tpl: CompileTemplate) -> bytes:
    """Render a .docx chapter to PDF via ReportLab when LibreOffice is unavailable."""
    src = Document(io.BytesIO(ch_in.content))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=tpl.margin_left_in * inch,
        rightMargin=tpl.margin_right_in * inch,
        topMargin=tpl.margin_top_in * inch,
        bottomMargin=tpl.margin_bottom_in * inch,
    )
    leading = tpl.font_size_pt * tpl.line_spacing
    h_style = ParagraphStyle(
        "PVChHead", fontName="Times-Bold", fontSize=12, leading=leading, alignment=1, spaceAfter=12
    )
    b_style = ParagraphStyle(
        "PVChBody", fontName="Times-Roman", fontSize=12, leading=leading, alignment=4, spaceAfter=6
    )

    story: list[Any] = []
    paras = [" ".join(p.text.split()) for p in src.paragraphs if p.text.strip()]
    if not paras or not _CHAPTER_HEADING_RE.match(paras[0]):
        ch_word = _CHAPTER_WORDS.get(ch_in.chapter.number, str(ch_in.chapter.number))
        ch_heading = escape(f"CHAPTER {ch_word}: {ch_in.chapter.title.upper()}")
        story.append(Paragraph(ch_heading, h_style))
    for line in paras:
        story.append(Paragraph(escape(line), b_style))
    if not story:
        story.append(Paragraph(escape(ch_in.chapter.title), h_style))
    doc.build(story)
    return buf.getvalue()


def _stamp_page_number_overlay(width: float, height: float, label: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setFont("Times-Roman", 11)
    c.drawCentredString(width / 2.0, 0.55 * inch, label)
    c.save()
    return buf.getvalue()


def compile_project_pdf(
    *,
    project: ProjectResponse,
    chapters: list[ChapterInput],
    is_draft: bool = False,
    template_id: str | None = None,
    appendix_bytes: bytes | None = None,
) -> bytes:
    """Compile the full project into a PDF with Roman front matter and Arabic chapter numbering."""
    tpl = get_compile_template(template_id or project.compile_template)
    ordered = sorted(chapters, key=lambda c: c.chapter.number)
    all_docx = all(c.file_type == "docx" for c in ordered)

    # Best fidelity for all-Word projects: compile .docx then convert via headless LibreOffice.
    if all_docx and libreoffice_available():
        docx_bytes = compile_project_docx(
            project=project,
            chapters=ordered,
            is_draft=is_draft,
            template_id=tpl.id,
            appendix_bytes=appendix_bytes,
        )
        converted = _convert_docx_bytes_to_pdf_libreoffice(docx_bytes)
        if converted is not None:
            return converted

    # Pure-Python path (works on Vercel serverless & for PDF/mixed chapters):
    # 1. Generate front matter PDF via ReportLab.
    front_pdf = _build_front_matter_pdf(
        project=project, chapters=ordered, is_draft=is_draft, tpl=tpl
    )
    writer = PdfWriter()

    front_reader = PdfReader(io.BytesIO(front_pdf))
    for idx, page in enumerate(front_reader.pages):
        dest_page = writer.add_page(page)
        # Cover page (idx == 0) has no page number; subsequent front-matter pages get i, ii, iii...
        if idx > 0:
            w = float(dest_page.mediabox.width)
            h = float(dest_page.mediabox.height)
            overlay_reader = PdfReader(io.BytesIO(_stamp_page_number_overlay(w, h, to_roman(idx))))
            dest_page.merge_page(overlay_reader.pages[0])

    # 2. Merge Chapters 1-5 PDFs (converting any .docx chapter if mixed) and stamp Arabic 1, 2, 3...
    arabic_num = 1
    for ch_in in ordered:
        if ch_in.file_type == "pdf":
            ch_pdf_bytes = ch_in.content
        else:
            ch_pdf_bytes = _render_docx_chapter_to_pdf_fallback(ch_in, tpl)
        ch_reader = PdfReader(io.BytesIO(ch_pdf_bytes))
        for page in ch_reader.pages:
            dest_page = writer.add_page(page)
            w = float(dest_page.mediabox.width)
            h = float(dest_page.mediabox.height)
            overlay_reader = PdfReader(
                io.BytesIO(_stamp_page_number_overlay(w, h, str(arabic_num)))
            )
            dest_page.merge_page(overlay_reader.pages[0])
            arabic_num += 1

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
