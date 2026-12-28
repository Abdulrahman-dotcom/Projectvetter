import io
import zipfile

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.services.upload_security import (
    enforce_document_limits,
    sanitise_filename,
    validate_chapter_upload,
)
from tests.conftest import make_auth_headers, make_valid_docx, make_valid_pdf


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


def test_enforces_word_and_page_caps() -> None:
    enforce_document_limits(word_count=5000, page_count=20)
    with pytest.raises(HTTPException) as word_exc:
        enforce_document_limits(word_count=30_000, page_count=40)
    assert word_exc.value.status_code == 400
    assert "words" in str(word_exc.value.detail).lower()

    with pytest.raises(HTTPException) as page_exc:
        enforce_document_limits(word_count=5000, page_count=95)
    assert page_exc.value.status_code == 400
    assert "pages" in str(page_exc.value.detail).lower()


def test_upload_idempotency_and_superseded_notes(api: TestClient) -> None:
    from tests.test_phase2_vetting import make_rich_docx

    headers = make_auth_headers("idem-user", "idem@unilag.edu.ng")
    proj = api.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "topic": "Solar Microgrids for Small Businesses in Kano",
            "school": "Bayero University Kano",
            "department": "Electrical Engineering",
        },
    ).json()
    ch1_id = proj["chapters"][0]["id"]
    draft1 = make_rich_docx(include_citations=False)

    # Same Idempotency-Key twice returns the same version without creating a duplicate.
    up1 = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers={**headers, "Idempotency-Key": "upload-attempt-1"},
        files={"file": ("v1.docx", draft1, "application/octet-stream")},
    )
    up1_dup = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers={**headers, "Idempotency-Key": "upload-attempt-1"},
        files={"file": ("v1.docx", draft1, "application/octet-stream")},
    )
    assert up1.status_code == 201 and up1_dup.status_code == 201
    assert up1.json()["id"] == up1_dup.json()["id"]
    v1_id = up1.json()["id"]

    # Re-uploading a new file creates v2 and marks v1's open issues as superseded.
    draft2 = make_rich_docx(include_citations=True)
    up2 = api.post(
        f"/api/v1/chapters/{ch1_id}/versions",
        headers={**headers, "Idempotency-Key": "upload-attempt-2"},
        files={"file": ("v2.docx", draft2, "application/octet-stream")},
    )
    assert up2.status_code == 201
    assert up2.json()["version_no"] == 2

    old_rep = api.get(f"/api/v1/versions/{v1_id}/report", headers=headers).json()
    assert old_rep["issues"]
    assert all(i["status"] == "superseded" for i in old_rep["issues"])
