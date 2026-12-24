import io

from docx import Document

from app.services.parsing.models import (
    MIN_VETTABLE_WORDS,
    HeadingItem,
    ParsedDocument,
    compute_text_hash,
    detect_heading_level,
    extract_citations,
    extract_figure_captions,
)


def parse_docx(content: bytes) -> ParsedDocument:
    doc = Document(io.BytesIO(content))
    headings: list[HeadingItem] = []
    paragraphs: list[str] = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name or "") if para.style else ""
        if style_name.lower().startswith("heading"):
            parts = style_name.split()
            level = int(parts[-1]) if parts and parts[-1].isdigit() else 1
            level = max(1, min(6, level))
            headings.append(HeadingItem(level=level, text=text))
        else:
            inferred = detect_heading_level(text)
            if inferred is not None:
                headings.append(HeadingItem(level=inferred, text=text))
        paragraphs.append(text)

    tables_count = len(doc.tables)
    raw_text = "\n\n".join(paragraphs)
    words = raw_text.split()
    word_count = len(words)
    warnings: list[str] = []
    is_too_short = word_count < MIN_VETTABLE_WORDS
    if is_too_short:
        warnings.append(
            f"Only {word_count} words were found in this document. "
            "Upload a fuller draft so Dr. AI can give reliable chapter feedback."
        )

    return ParsedDocument(
        word_count=word_count,
        headings=headings,
        paragraphs=paragraphs,
        tables_count=tables_count,
        figures=extract_figure_captions(paragraphs),
        citations=extract_citations(raw_text),
        raw_text=raw_text,
        extracted_text_hash=compute_text_hash(raw_text),
        is_too_short=is_too_short,
        is_likely_scanned=False,
        warnings=warnings,
    )
