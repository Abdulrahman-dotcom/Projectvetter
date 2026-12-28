import io
import zipfile

import jwt
import pytest
from fastapi.testclient import TestClient

from app.api.chapters import reset_upload_idempotency_cache
from app.api.compile import reset_compile_cache
from app.api.exports import reset_export_artifact_cache
from app.api.submit import reset_exports_store
from app.config import get_settings
from app.db.repository import reset_in_memory_store
from app.jobs.queue import reset_in_memory_queue
from app.main import create_app
from app.services.billing_store import reset_billing_store
from app.services.rate_limit import (
    coach_rate_limiter,
    export_rate_limiter,
    upload_rate_limiter,
)

TEST_SECRET = "test-only-hs256-secret-with-32-bytes-minimum"  # noqa: S105


@pytest.fixture(autouse=True)
def _test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DEV_AUTH_SECRET", TEST_SECRET)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    get_settings.cache_clear()
    reset_in_memory_store()
    reset_in_memory_queue()
    reset_billing_store()
    reset_exports_store()
    reset_export_artifact_cache()
    reset_compile_cache()
    reset_upload_idempotency_cache()
    upload_rate_limiter.reset()
    coach_rate_limiter.reset()
    export_rate_limiter.reset()


@pytest.fixture
def api() -> TestClient:
    return TestClient(create_app())


def make_auth_headers(user_id: str, email: str = "student@unilag.edu.ng") -> dict[str, str]:
    token = jwt.encode({"sub": user_id, "email": email}, TEST_SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def make_valid_docx(include_macro: bool = False) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr(
            "word/document.xml",
            "<w:document><w:body><w:p><w:t>Chapter One</w:t></w:p></w:body></w:document>",
        )
        if include_macro:
            zf.writestr("word/vbaProject.bin", b"macro-bytes")
    return buf.getvalue()


def make_valid_pdf(encrypted: bool = False) -> bytes:
    body = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n"
    if encrypted:
        body += b"2 0 obj << /Encrypt 3 0 R >> endobj\n"
    body += b"%%EOF\n"
    return body
