import io
import zipfile

import pytest
from fastapi import HTTPException

from app.services.upload_security import sanitise_filename, validate_chapter_upload
from tests.conftest import make_valid_docx, make_valid_pdf


def test_accepts_valid_docx_and_pdf() -> None:
    docx = validate_chapter_upload("Chapter 1.docx", make_valid_docx(), max_upload_mb=10)
    assert docx.file_type == "docx"
    assert len(docx.content_hash) == 64

    pdf = validate_chapter_upload("Chapter 1.PDF", make_valid_pdf(), max_upload_mb=10)
    assert pdf.file_type == "pdf"

    bom_pdf = validate_chapter_upload(
        "Chapter 1 BOM.pdf", b"\xef\xbb\xbf" + make_valid_pdf(), max_upload_mb=10
    )
    assert bom_pdf.file_type == "pdf"


@pytest.mark.parametrize("name", ["ch1.doc", "ch1.docm", "ch1.txt", "evil.exe", "noext"])
def test_rejects_disallowed_extensions(name: str) -> None:
    with pytest.raises(HTTPException) as exc:
        validate_chapter_upload(name, b"hello", max_upload_mb=10)
    assert exc.value.status_code == 400


def test_rejects_empty_and_oversized_files() -> None:
    with pytest.raises(HTTPException) as empty_exc:
        validate_chapter_upload("empty.pdf", b"", max_upload_mb=10)
    assert empty_exc.value.status_code == 400

    oversized = b"%PDF-1.4\n" + b"0" * (2 * 1024 * 1024)
    with pytest.raises(HTTPException) as big_exc:
        validate_chapter_upload("huge.pdf", oversized, max_upload_mb=1)
    assert big_exc.value.status_code == 413


def test_rejects_spoofed_and_encrypted_pdf() -> None:
    with pytest.raises(HTTPException) as spoof:
        validate_chapter_upload("fake.pdf", b"not actually a pdf", max_upload_mb=10)
    assert spoof.value.status_code == 400

    with pytest.raises(HTTPException) as enc:
        validate_chapter_upload("locked.pdf", make_valid_pdf(encrypted=True), max_upload_mb=10)
    assert enc.value.status_code == 400
    assert "password" in str(enc.value.detail).lower()


def test_rejects_corrupt_incomplete_and_macro_docx() -> None:
    with pytest.raises(HTTPException):
        validate_chapter_upload("fake.docx", b"not a zip", max_upload_mb=10)

    # Valid zip but missing word/document.xml
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("hello.txt", "hi")
    with pytest.raises(HTTPException):
        validate_chapter_upload("zip.docx", buf.getvalue(), max_upload_mb=10)

    # Contains macro binary
    with pytest.raises(HTTPException) as macro:
        validate_chapter_upload("macro.docx", make_valid_docx(include_macro=True), max_upload_mb=10)
    assert "macro" in str(macro.value.detail).lower()


def test_sanitises_path_traversal_filenames() -> None:
    assert sanitise_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitise_filename(r"C:\Users\me\Desktop\My Chapter (Final!).docx") == (
        "My Chapter _Final_.docx"
    )
