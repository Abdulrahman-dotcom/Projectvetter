"""Phase 8 tests: PII scrubbing and Sentry DSN parsing in backend monitoring."""

from app.monitoring import parse_sentry_dsn, scrub_sentry_event


def test_scrub_sentry_event_removes_pii_and_document_text() -> None:
    raw = {
        "message": "Failed for ada@unilag.edu.ng while parsing draft",
        "user": {
            "id": "usr-123",
            "email": "ada@unilag.edu.ng",
            "username": "ada_unilag",
            "ip_address": "102.89.1.1",
        },
        "extra": {
            "password": "super-secret-password",
            "authorization": "Bearer eyJ123",
            "chapter_text": "Confidential Chapter 1 introduction text...",
            "safe_route": "/api/v1/chapters/upload",
        },
    }
    cleaned = scrub_sentry_event(raw)
    assert "ada@unilag.edu.ng" not in cleaned["message"]
    assert "[redacted-email]" in cleaned["message"]
    assert cleaned["user"] == {"id": "usr-123"}
    assert cleaned["extra"]["password"] == "[redacted]"  # noqa: S105
    assert cleaned["extra"]["authorization"] == "[redacted]"
    assert cleaned["extra"]["chapter_text"] == "[redacted]"
    assert cleaned["extra"]["safe_route"] == "/api/v1/chapters/upload"


def test_parse_sentry_dsn() -> None:
    parsed = parse_sentry_dsn("https://abc123key@o12345.ingest.sentry.io/67890")
    assert parsed == (
        "https://o12345.ingest.sentry.io/api/67890/envelope/",
        "abc123key",
    )
    assert parse_sentry_dsn("") is None
    assert parse_sentry_dsn("not-a-dsn") is None
