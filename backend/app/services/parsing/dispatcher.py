from app.schemas.config import FileType
from app.services.parsing.docx_parser import parse_docx
from app.services.parsing.models import ParsedDocument
from app.services.parsing.pdf_parser import parse_pdf


def parse_chapter(file_type: FileType, content: bytes) -> ParsedDocument:
    if file_type == "docx":
        return parse_docx(content)
    return parse_pdf(content)
