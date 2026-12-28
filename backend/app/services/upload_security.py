"""Validate uploaded chapter files (.docx and .pdf) before storing them.

Checks:
- Allowed extension (.docx or .pdf)
- Non-empty and within configured size cap
- Magic bytes and container structure (rejects spoofed extensions, macro-enabled
  .docm / vbaProject.bin, zip bombs, and password-protected / encrypted PDFs)
- Computes SHA-256 hash and sanitises the original filename
"""

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath

from fastapi import HTTPException, status

from app.schemas.config import FileType

PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB zip-bomb ceiling
MAX_DOCX_ENTRIES = 1000
MAX_CHAPTER_WORDS = 25_000
MAX_CHAPTER_PAGES = 80
_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._ -]+")


def enforce_document_limits(*, word_count: int, page_count: int | None) -> None:
    if page_count is not None and page_count > MAX_CHAPTER_PAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"This file has {page_count} pages, which exceeds the {MAX_CHAPTER_PAGES}-page "
                "limit per chapter. Please upload one chapter at a time or trim long appendices."
            ),
        )
    if word_count > MAX_CHAPTER_WORDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"This chapter has {word_count:,} words, which exceeds the "
                f"{MAX_CHAPTER_WORDS:,}-word limit per chapter. "
                "Please upload one chapter at a time."
            ),
        )


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    file_type: FileType
    size_bytes: int
    content_hash: str
    content: bytes


def sanitise_filename(raw_name: str | None) -> str:
    if not raw_name:
        return "chapter"
    # Strip any directory components (both POSIX and Windows paths).
    name = PureWindowsPath(PurePosixPath(raw_name).name).name
    cleaned = _SAFE_NAME_RE.sub("_", name).strip(" .")
    return cleaned[:140] or "chapter"


def _validate_pdf(content: bytes) -> None:
    if PDF_MAGIC not in content[:1024]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This file doesn't look like a valid PDF. Please export it again and retry.",
        )
    # Reject password-protected PDFs early so we don't store unreadable files.
    # Some valid PDFs carry an /Encrypt dict with an empty user password (owner-only
    # permissions); only reject if pdfplumber cannot open the file without a password.
    if b"/Encrypt" in content:
        import pdfplumber

        try:
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                if len(pdf.pages) > 0:
                    return
        except Exception:  # noqa: S110
            pass
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "This PDF is password-protected or encrypted. "
                "Please remove the password and upload it again."
            ),
        )


def _validate_docx(content: bytes) -> None:
    if not content.startswith(ZIP_MAGIC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "This file doesn't look like a valid Word (.docx) document. "
                "If it's an older .doc file, save it as .docx in Word first."
            ),
        )
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="This Word file has too many internal items to process safely.",
                )
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="This Word file expands to an unusually large size and was rejected.",
                )
            names = {info.filename for info in infos}
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This Word (.docx) file appears corrupted. Please re-save it in Word and retry.",
        ) from exc

    if "[Content_Types].xml" not in names or "word/document.xml" not in names:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This file is not a valid Word (.docx) document.",
        )

    if any(name.lower().endswith("vbaproject.bin") for name in names):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Files containing macros are not allowed for security reasons. "
                "Please save a plain .docx copy without macros."
            ),
        )


def validate_chapter_upload(
    filename: str | None,
    content: bytes,
    max_upload_mb: int,
) -> ValidatedUpload:
    clean_name = sanitise_filename(filename)
    lower = clean_name.lower()

    if lower.endswith(".docx"):
        file_type: FileType = "docx"
    elif lower.endswith(".pdf"):
        file_type = "pdf"
    elif lower.endswith(".doc"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Older .doc files are not supported. "
                "Please save your file as Word (.docx) or PDF (.pdf) and try again."
            ),
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a Word (.docx) or PDF (.pdf) file.",
        )

    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This file is empty. Please check the file and try again.",
        )

    max_bytes = max_upload_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"This file is larger than the {max_upload_mb} MB limit. "
                "Try compressing images or splitting appendices."
            ),
        )

    if file_type == "pdf":
        _validate_pdf(content)
    else:
        _validate_docx(content)

    content_hash = hashlib.sha256(content).hexdigest()
    return ValidatedUpload(
        filename=clean_name,
        file_type=file_type,
        size_bytes=size_bytes,
        content_hash=content_hash,
        content=content,
    )
