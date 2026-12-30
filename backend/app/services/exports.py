"""Generate PDF (ReportLab), PPTX (python-pptx), DOCX (python-docx), and ZIP exports.

All libraries used here (reportlab, python-pptx, python-docx) are pure Python and
require zero extra OS/system packages (no Cairo, Pango, or GTK needed on Vercel).
"""

import io
import re
import zipfile
from datetime import UTC, datetime
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PptxRGBColor
from pptx.util import Inches
from pptx.util import Pt as PptxPt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.panel_questions import PanelQuestionItem
from app.schemas.project import ChapterResponse, ProjectResponse
from app.schemas.vetting import VettingReportResponse

PANEL_QUESTIONS_DISCLAIMER = "Practice questions, not a prediction of what your panel will ask."

_PRIMARY_HEX = "#1D4ED8"
_PRIMARY_RGB = (29, 78, 216)
_DARK_HEX = "#0F172A"
_MUTED_HEX = "#475569"
_BORDER_HEX = "#CBD5E1"
_LIGHT_BG_HEX = "#EFF4FF"


def safe_filename_part(raw: str | None, fallback: str = "student") -> str:
    clean = re.sub(r"[^A-Za-z0-9_-]+", "_", (raw or "").strip()).strip("_")
    return clean[:32] or fallback


def build_export_filename(username: str | None, item: str, ext: str) -> str:
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    user_part = safe_filename_part(username, "student")
    item_part = safe_filename_part(item, "Export")
    return f"ProjectVetter_{user_part}_{item_part}_{today}.{ext}"


def build_mock_panel_questions(
    project: ProjectResponse,
    reports_by_chapter: dict[str, VettingReportResponse | None],
) -> list[tuple[str, str]]:
    """Build 15 grounded defense panel questions tailored to the student's project."""
    topic = project.topic
    dept = project.department or "your department"
    school = project.school or "your institution"
    ch_titles = {c.number: c.title for c in project.chapters}

    questions: list[tuple[str, str]] = [
        (
            "Problem & Motivation",
            f"In one minute, what specific real-world gap motivated your study on '{topic}', "
            "and why does it matter right now?",
        ),
        (
            "Scope & Delimitation",
            f"Why did you scope this study to {school} / your chosen setting, and what is "
            "explicitly outside the scope of your work?",
        ),
        (
            "Aim & Objectives",
            "How does each of your specific objectives map directly to the results you presented?",
        ),
        (
            "Literature Gap",
            f"Which two prior studies in your {ch_titles.get(2, 'Literature Review')} are closest "
            "to your work, and how does your approach improve on them?",
        ),
        (
            "Theoretical Framework",
            f"Why was your chosen theoretical or conceptual framework the best fit for {dept}?",
        ),
        (
            "Methodology Choice",
            f"In {ch_titles.get(3, 'Methodology')}, why did you choose this research design or "
            "architecture over the main alternative?",
        ),
        (
            "Data & Sampling",
            "How did you determine your sample size, dataset, or test parameters, and how did "
            "you avoid selection bias?",
        ),
        (
            "Validity & Reliability",
            "How can the panel be confident that your measurements, instruments, or evaluation "
            "metrics are both valid and reproducible?",
        ),
        (
            "Key Findings",
            f"What is the single most surprising or decisive finding in "
            f"{ch_titles.get(4, 'Results and Discussion')}, and what explains it?",
        ),
        (
            "Comparison with Prior Work",
            "Where do your findings agree with earlier studies, and where do they disagree?",
        ),
        (
            "Limitations",
            "What is the biggest technical, data, or methodological limitation of your project, "
            "and how does it affect your conclusions?",
        ),
        (
            "Practical Impact",
            "If an organisation or practitioner adopted your solution tomorrow, what would it "
            "take to deploy and maintain it?",
        ),
        (
            "Ethics & Safety",
            "What ethical, privacy, safety, or sustainability considerations arose in your study "
            "and how did you address them?",
        ),
        (
            "Original Contribution",
            "What is your own original contribution here, separate from existing libraries, "
            "instruments, or prior frameworks?",
        ),
        (
            "Future Work",
            f"Based on {ch_titles.get(5, 'Conclusion')}, if you had six more months to extend "
            "this project, what single improvement would you prioritise first?",
        ),
    ]

    # Ground the last questions in any actual open review notes if present.
    open_notes: list[tuple[int, str, str]] = []
    for ch in project.chapters:
        rep = reports_by_chapter.get(ch.id)
        if rep:
            for issue in rep.issues:
                if issue.status == "open":
                    open_notes.append((ch.number, issue.category, issue.explanation))
    if open_notes:
        ch_no, cat, explanation = open_notes[0]
        questions[-1] = (
            f"Chapter {ch_no} Follow-Up ({cat})",
            f"A reviewer noted an open point in Chapter {ch_no} ({cat}): {explanation} "
            "How would you defend or address this before the panel?",
        )

    return questions


def _pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "PVTitle",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor(_PRIMARY_HEX),
            spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "PVSub",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor(_MUTED_HEX),
            spaceAfter=12,
        ),
        "h2": ParagraphStyle(
            "PVH2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=colors.HexColor(_DARK_HEX),
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "PVBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor(_DARK_HEX),
            spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "PVSmall",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor(_MUTED_HEX),
            spaceAfter=4,
        ),
    }


def generate_readiness_pdf(
    project: ProjectResponse,
    reports_by_chapter: dict[str, VettingReportResponse | None],
    ready_score_threshold: int,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=f"Readiness Report - {project.topic}",
    )
    s = _pdf_styles()
    story: list[object] = []

    story.append(Paragraph("ProjectVetter AI — Final Readiness Report", s["title"]))
    meta = f"{project.topic} · {project.school} · {project.department}"
    if project.supervisor_name:
        meta += f" · Supervisor: {project.supervisor_name}"
    story.append(Paragraph(escape(meta), s["subtitle"]))

    ready_count = sum(1 for c in project.chapters if c.status == "ready")
    open_notes = 0
    for ch in project.chapters:
        rep = reports_by_chapter.get(ch.id)
        if rep is not None:
            open_notes += sum(1 for i in rep.issues if i.status == "open")
    verdict = (
        "Defense Ready (all 5 chapters approved and zero open notes)"
        if len(project.chapters) == 5 and ready_count == 5 and open_notes == 0
        else (
            f"In Progress ({ready_count} of {len(project.chapters)} chapters ready, "
            f"{open_notes} open notes)"
        )
    )
    story.append(Paragraph(f"<b>Overall status:</b> {escape(verdict)}", s["body"]))
    story.append(
        Paragraph(
            f"Recommended chapter ready score: {ready_score_threshold}% · "
            f"Generated {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}",
            s["small"],
        )
    )
    story.append(Spacer(1, 8))

    # Chapter summary table
    rows: list[list[str]] = [["Ch", "Title", "Status", "Score", "Open Notes"]]
    for ch in project.chapters:
        rep = reports_by_chapter.get(ch.id)
        score_str = f"{rep.overall_score}%" if rep else "—"
        ch_open = sum(1 for i in rep.issues if i.status == "open") if rep else 0
        rows.append(
            [
                str(ch.number),
                ch.title[:48],
                ch.status.replace("_", " ").title(),
                score_str,
                str(ch_open),
            ]
        )

    tbl = Table(rows, colWidths=[1.2 * cm, 7.6 * cm, 3.2 * cm, 2.2 * cm, 2.4 * cm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(_LIGHT_BG_HEX)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(_PRIMARY_HEX)),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(_BORDER_HEX)),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(tbl)

    # Feedback checklist per chapter
    story.append(Spacer(1, 10))
    story.append(Paragraph("Feedback Checklist", s["h2"]))
    for ch in project.chapters:
        rep = reports_by_chapter.get(ch.id)
        story.append(Paragraph(escape(f"Chapter {ch.number}: {ch.title}"), s["h2"]))
        if rep is None:
            story.append(Paragraph("No review report uploaded yet.", s["small"]))
            continue
        story.append(Paragraph(escape(rep.summary), s["body"]))
        if not rep.issues:
            story.append(Paragraph("No open issues recorded.", s["small"]))
        else:
            for issue in rep.issues:
                line = (
                    f"<b>[{escape(issue.severity.upper())}] {escape(issue.category)}:</b> "
                    f"{escape(issue.explanation)} <i>Fix:</i> {escape(issue.suggested_fix)}"
                )
                story.append(Paragraph(line, s["body"]))

    doc.build(story)
    return buf.getvalue()


def generate_chapter_report_pdf(
    project: ProjectResponse,
    chapter: ChapterResponse,
    report: VettingReportResponse,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=f"Chapter {chapter.number} Review - {chapter.title}",
    )
    s = _pdf_styles()
    story: list[object] = [
        Paragraph(
            escape(f"Chapter {chapter.number}: {chapter.title} — Dr. AI Review"),
            s["title"],
        ),
        Paragraph(
            escape(
                f"{project.topic} · Version {report.version_no} · Score: {report.overall_score}% "
                f"(Recommended: {report.ready_score_threshold}%)"
            ),
            s["subtitle"],
        ),
        Paragraph("Summary", s["h2"]),
        Paragraph(escape(report.summary), s["body"]),
    ]

    if report.rubric_scores:
        story.append(Paragraph("Rubric Breakdown", s["h2"]))
        rubric_rows = [["Criterion", "Score", "Notes"]] + [
            [r.label, f"{r.score}%", r.comment[:95]] for r in report.rubric_scores
        ]
        tbl = Table(rubric_rows, colWidths=[4.8 * cm, 2.0 * cm, 9.8 * cm])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(_LIGHT_BG_HEX)),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(_PRIMARY_HEX)),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(_BORDER_HEX)),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(tbl)

    story.append(Paragraph(f"Prioritised Feedback ({len(report.issues)})", s["h2"]))
    if not report.issues:
        story.append(Paragraph("No issues found for this version.", s["body"]))
    else:
        for issue in report.issues:
            loc = f" ({issue.location_hint})" if issue.location_hint else ""
            story.append(
                Paragraph(
                    f"<b>[{escape(issue.severity.upper())}] {escape(issue.category)}"
                    f"{escape(loc)}:</b> {escape(issue.explanation)}<br/>"
                    f"<i>How to fix:</i> {escape(issue.suggested_fix)}",
                    s["body"],
                )
            )

    doc.build(story)
    return buf.getvalue()


def generate_chapter_report_docx(
    project: ProjectResponse,
    chapter: ChapterResponse,
    report: VettingReportResponse,
) -> bytes:
    doc = Document()
    h = doc.add_heading(f"Chapter {chapter.number}: {chapter.title} — Dr. AI Review", level=1)
    if h.runs:
        h.runs[0].font.color.rgb = RGBColor(*_PRIMARY_RGB)

    doc.add_paragraph(
        f"Project: {project.topic}\n"
        f"Version: {report.version_no} | Score: {report.overall_score}% "
        f"(Recommended: {report.ready_score_threshold}%)"
    )
    doc.add_heading("Summary", level=2)
    doc.add_paragraph(report.summary)

    if report.rubric_scores:
        doc.add_heading("Rubric Breakdown", level=2)
        for r in report.rubric_scores:
            p = doc.add_paragraph(style="List Bullet")
            run = p.add_run(f"{r.label} ({r.score}%): ")
            run.bold = True
            p.add_run(r.comment)

    doc.add_heading(f"Prioritised Feedback ({len(report.issues)})", level=2)
    if not report.issues:
        doc.add_paragraph("No issues recorded for this chapter version.")
    else:
        for issue in report.issues:
            p = doc.add_paragraph(style="List Bullet")
            head = p.add_run(f"[{issue.severity.upper()}] {issue.category}: ")
            head.bold = True
            p.add_run(f"{issue.explanation} — Suggested fix: {issue.suggested_fix}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def generate_questions_pdf(
    project: ProjectResponse,
    reports_by_chapter: dict[str, VettingReportResponse | None],
    cached_questions: list[PanelQuestionItem] | None = None,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=f"Likely Panel Questions - {project.topic}",
    )
    s = _pdf_styles()

    story: list[object] = [
        Paragraph("ProjectVetter AI — Likely Defense Panel Questions", s["title"]),
        Paragraph(
            escape(f"{project.topic} · {project.school} · {project.department}"),
            s["subtitle"],
        ),
        Paragraph(
            f"<i>{escape(PANEL_QUESTIONS_DISCLAIMER)}</i> "
            "Practice answering each question aloud in 60–90 seconds, citing concrete figures, "
            "methods, and references from your chapters.",
            s["body"],
        ),
        Spacer(1, 6),
    ]

    if cached_questions:
        by_chapter: dict[int, list[PanelQuestionItem]] = {}
        for item in cached_questions:
            by_chapter.setdefault(item.chapter_number, []).append(item)
        q_idx = 1
        for ch_num in sorted(by_chapter):
            items = by_chapter[ch_num]
            story.append(
                Paragraph(
                    escape(f"Chapter {ch_num}: {items[0].chapter_title}"),
                    s["h2"],
                )
            )
            for item in items:
                story.append(
                    Paragraph(
                        f"<b>{q_idx}. [{escape(item.theme)}]</b> {escape(item.question)}<br/>"
                        f"<i>What a good answer covers:</i> {escape(item.answer_hint)}",
                        s["body"],
                    )
                )
                q_idx += 1
    else:
        questions = build_mock_panel_questions(project, reports_by_chapter)
        for idx, (theme, q_text) in enumerate(questions, start=1):
            story.append(
                Paragraph(
                    f"<b>{idx}. {escape(theme)}:</b> {escape(q_text)}",
                    s["body"],
                )
            )

    doc.build(story)
    return buf.getvalue()


def generate_questions_docx(
    project: ProjectResponse,
    reports_by_chapter: dict[str, VettingReportResponse | None],
    cached_questions: list[PanelQuestionItem] | None = None,
) -> bytes:
    doc = Document()
    h = doc.add_heading("ProjectVetter AI — Likely Defense Panel Questions", level=1)
    if h.runs:
        h.runs[0].font.color.rgb = RGBColor(*_PRIMARY_RGB)

    sub = doc.add_paragraph(f"{project.topic} | {project.school} | {project.department}")
    for run in sub.runs:
        run.font.size = Pt(10)

    disc = doc.add_paragraph(
        f"{PANEL_QUESTIONS_DISCLAIMER} Use this sheet to rehearse concise 60–90 second "
        "answers before your defense panel."
    )
    for run in disc.runs:
        run.italic = True

    if cached_questions:
        by_chapter: dict[int, list[PanelQuestionItem]] = {}
        for item in cached_questions:
            by_chapter.setdefault(item.chapter_number, []).append(item)
        q_idx = 1
        for ch_num in sorted(by_chapter):
            items = by_chapter[ch_num]
            doc.add_heading(f"Chapter {ch_num}: {items[0].chapter_title}", level=2)
            for item in items:
                p = doc.add_paragraph()
                lead = p.add_run(f"{q_idx}. [{item.theme}] ")
                lead.bold = True
                p.add_run(item.question)
                hint_p = doc.add_paragraph()
                h_lead = hint_p.add_run("What a good answer covers: ")
                h_lead.italic = True
                h_lead.bold = True
                hint_p.add_run(item.answer_hint)
                q_idx += 1
    else:
        for idx, (theme, q_text) in enumerate(
            build_mock_panel_questions(project, reports_by_chapter), start=1
        ):
            p = doc.add_paragraph()
            lead = p.add_run(f"{idx}. {theme}: ")
            lead.bold = True
            p.add_run(q_text)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def generate_defense_slides_pptx(
    project: ProjectResponse,
    reports_by_chapter: dict[str, VettingReportResponse | None],
) -> bytes:
    """Generate an 11-slide final-year defense outline tailored to the student's project."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    def add_slide(title_text: str, bullets: list[str]) -> None:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        title = slide.shapes.title
        if title is not None:
            title.text = title_text
            for p in title.text_frame.paragraphs:
                for run in p.runs:
                    run.font.color.rgb = PptxRGBColor(*_PRIMARY_RGB)  # type: ignore[no-untyped-call]
                    run.font.bold = True
        body = slide.placeholders[1]
        tf = body.text_frame
        tf.clear()
        for i, line in enumerate(bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = line
            p.level = 0
            p.font.size = PptxPt(20)

    ch_map = {c.number: c for c in project.chapters}

    def ch_label(num: int, fallback: str) -> str:
        ch = ch_map.get(num)
        return ch.title if ch else fallback

    def ch_score_line(num: int) -> str | None:
        ch = ch_map.get(num)
        if not ch:
            return None
        rep = reports_by_chapter.get(ch.id)
        return f"Dr. AI readiness score: {rep.overall_score}%" if rep else None

    # Slide 1: Cover
    cover = prs.slides.add_slide(prs.slide_layouts[0])
    if cover.shapes.title is not None:
        cover.shapes.title.text = project.topic
    subtitle_parts = [p for p in [project.department, project.school] if p]
    if project.supervisor_name:
        subtitle_parts.append(f"Supervisor: {project.supervisor_name}")
    cover.placeholders[1].text = " · ".join(subtitle_parts) or "Final-Year Project Defense"

    # Slide 2: Presentation Outline
    add_slide(
        "Presentation Outline",
        [f"Chapter {c.number}: {c.title}" for c in project.chapters]
        + ["Key Takeaways, Limitations & Panel Q&A"],
    )

    # Slide 3: Background & Problem Statement
    s3 = [
        f"Context & motivation for studying '{project.topic}'",
        "Core gap or challenge observed in practice",
        "Why solving this problem matters now",
    ]
    if score1 := ch_score_line(1):
        s3.append(score1)
    add_slide(f"1. Background & Problem ({ch_label(1, 'Introduction')})", s3)

    # Slide 4: Aim, Objectives & Scope
    add_slide(
        "2. Aim, Specific Objectives & Scope",
        [
            "Overarching aim of the project",
            "3–4 measurable specific objectives",
            f"Scope & delimitations ({project.school or 'study setting'})",
        ],
    )

    # Slide 5: Literature Review & Research Gap
    s5 = [
        "Key prior studies & theoretical framework",
        "Strengths and limitations of existing approaches",
        "Exact gap this project fills",
    ]
    if score2 := ch_score_line(2):
        s5.append(score2)
    add_slide(f"3. {ch_label(2, 'Literature Review')} & Gap", s5)

    # Slide 6: Methodology & Design
    s6 = [
        "Overall research design / system architecture",
        "Justification for chosen method over alternatives",
        "Step-by-step workflow or implementation stages",
    ]
    if score3 := ch_score_line(3):
        s6.append(score3)
    add_slide(f"4. {ch_label(3, 'Methodology')} & Design", s6)

    # Slide 7: Data, Sampling & Validation
    add_slide(
        "5. Data, Instruments & Validation",
        [
            "Data sources, sample size, or test environment",
            "Instruments, tools, and evaluation metrics used",
            "Reliability, validity, and ethical considerations",
        ],
    )

    # Slide 8: Key Results & Findings
    s8 = [
        "Headline quantitative / qualitative results",
        "Key tables, charts, or system benchmarks",
        "Direct evidence answering each objective",
    ]
    if score4 := ch_score_line(4):
        s8.append(score4)
    add_slide(f"6. {ch_label(4, 'Results and Discussion')}", s8)

    # Slide 9: Discussion & Comparison
    add_slide(
        "7. Discussion & Objective Alignment",
        [
            "How results compare with prior literature",
            "What worked as expected vs. unexpected findings",
            "Practical implications for stakeholders",
        ],
    )

    # Slide 10: Conclusion, Limitations & Recommendations
    s10 = [
        "Summary of original contribution",
        "Honest technical or methodological limitations",
        "Actionable recommendations & future work",
    ]
    if score5 := ch_score_line(5):
        s10.append(score5)
    add_slide(f"8. {ch_label(5, 'Conclusion & Recommendations')}", s10)

    # Slide 11: Q&A
    add_slide(
        "Thank You — Questions & Discussion",
        [
            f"Project: {project.topic}",
            "Prepared with ProjectVetter AI Defense Pack",
            "Ready for panel questions",
        ],
    )

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def generate_defense_pack_zip(
    *,
    username: str | None,
    project: ProjectResponse,
    reports_by_chapter: dict[str, VettingReportResponse | None],
    ready_score_threshold: int,
    cached_questions: list[PanelQuestionItem] | None = None,
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            build_export_filename(username, "ReadinessReport", "pdf"),
            generate_readiness_pdf(project, reports_by_chapter, ready_score_threshold),
        )
        zf.writestr(
            build_export_filename(username, "DefenseSlides", "pptx"),
            generate_defense_slides_pptx(project, reports_by_chapter),
        )
        zf.writestr(
            build_export_filename(username, "LikelyPanelQuestions", "pdf"),
            generate_questions_pdf(project, reports_by_chapter, cached_questions),
        )
        zf.writestr(
            build_export_filename(username, "LikelyPanelQuestions", "docx"),
            generate_questions_docx(project, reports_by_chapter, cached_questions),
        )
    return buf.getvalue()
