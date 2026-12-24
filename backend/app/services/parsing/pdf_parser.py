import io

import pdfplumber

from app.services.parsing.models import (
    MIN_VETTABLE_WORDS,
    HeadingItem,
    ParsedDocument,
    compute_text_hash,
    detect_heading_level,
    extract_citations,
    extract_figure_captions,
)


def parse_pdf(content: bytes) -> ParsedDocument:
    headings: list[HeadingItem] = []
    paragraphs: list[str] = []
    tables_count = 0
    page_count = 0

    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            page_count = len(pdf.pages)
            for page in pdf.pages:
                text = page.extract_text() or ""
                for raw_line in text.splitlines():
                    line = raw_line.strip()
                    if not line:
                        continue
                    level = detect_heading_level(line)
                    if level is not None:
                        headings.append(HeadingItem(level=level, text=line))
                    paragraphs.append(line)
                try:
                    tables = page.extract_tables() or []
                    tables_count += len(tables)
                except Exception:  # noqa: S110
                    # Table extraction on quirky PDFs should never crash parsing.
                    pass
    except Exception:
        return ParsedDocument(
            word_count=0,
            page_count=0,
            extracted_text_hash=compute_text_hash(""),
            is_too_short=True,
            is_likely_scanned=True,
            warnings=[
                "We could not read text from this PDF. "
                "Please re-export it or upload your original Word (.docx) file."
            ],
        )

    raw_text = "\n\n".join(paragraphs)
    word_count = len(raw_text.split())
    warnings: list[str] = []
    is_likely_scanned = page_count > 0 and (word_count / page_count) < 15
    is_too_short = word_count < MIN_VETTABLE_WORDS

    if is_likely_scanned:
        warnings.append(
            "This PDF appears to be a scanned image with very little readable text. "
            "Please upload the original Word (.docx) file or a text-based PDF."
        )
    elif is_too_short:
        warnings.append(
            f"Only {word_count} words were extracted from this PDF. "
            "Upload a fuller draft so Dr. AI can review it accurately."
        )

    return ParsedDocument(
        word_count=word_count,
        page_count=page_count,
        headings=headings,
        paragraphs=paragraphs,
        tables_count=tables_count,
        figures=extract_figure_captions(paragraphs),
        citations=extract_citations(raw_text),
        raw_text=raw_text,
        extracted_text_hash=compute_text_hash(raw_text),
        is_too_short=is_too_short,
        is_likely_scanned=is_likely_scanned,
        warnings=warnings,
    )
