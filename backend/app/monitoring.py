"""Lightweight, PII-scrubbed error tracking (Sentry Envelope API)."""

from __future__ import annotations

import json
import logging
import re
import traceback
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx

from app.config import Settings

logger = logging.getLogger("projectvetter.monitoring")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "password",
        "passwd",
        "secret",
        "token",
        "access_token",
        "refresh_token",
        "api_key",
        "apikey",
        "email",
        "phone",
        "full_name",
        "text",
        "content",
        "chapter_text",
        "document",
        "document_text",
        "body",
        "file",
    }
)


def scrub_value(value: Any, *, max_str_len: int = 300) -> Any:
    """Recursively redact emails, secrets, and document payloads from telemetry."""
    if isinstance(value, str):
        cleaned = EMAIL_RE.sub("[redacted-email]", value)
        if len(cleaned) > max_str_len:
            return cleaned[:max_str_len] + "…[truncated]"
        return cleaned
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            key_lower = str(k).lower()
            if key_lower in SENSITIVE_KEYS or any(
                s in key_lower for s in ("password", "secret", "token", "email", "auth")
            ):
                out[k] = "[redacted]"
            else:
                out[k] = scrub_value(v, max_str_len=max_str_len)
        return out
    if isinstance(value, list):
        return [scrub_value(item, max_str_len=max_str_len) for item in value[:50]]
    return value


def scrub_sentry_event(event: dict[str, Any]) -> dict[str, Any]:
    """Scrub all PII and document content from a Sentry event payload."""
    scrubbed = scrub_value(event)
    assert isinstance(scrubbed, dict)
    # Never send user email, username, or IP address.
    if isinstance(scrubbed.get("user"), dict):
        scrubbed["user"] = {
            k: v for k, v in scrubbed["user"].items() if k == "id"
        }
    return scrubbed


def parse_sentry_dsn(dsn: str) -> tuple[str, str] | None:
    """Return (envelope_url, public_key) for a valid Sentry DSN, or None."""
    raw = dsn.strip()
    if not raw:
        return None
    parsed = urlparse(raw)
    if not parsed.scheme or not parsed.hostname or not parsed.username:
        return None
    project_id = parsed.path.strip("/").split("/")[-1]
    if not project_id.isdigit():
        return None
    port = f":{parsed.port}" if parsed.port else ""
    envelope_url = f"{parsed.scheme}://{parsed.hostname}{port}/api/{project_id}/envelope/"
    return envelope_url, parsed.username


async def capture_exception(
    exc: BaseException,
    settings: Settings,
    *,
    method: str = "",
    path: str = "",
) -> bool:
    """Send a PII-scrubbed exception event to Sentry when SENTRY_DSN is configured."""
    parsed = parse_sentry_dsn(settings.sentry_dsn)
    if parsed is None:
        return False

    envelope_url, public_key = parsed
    event_id = uuid.uuid4().hex
    tb_lines = traceback.format_exception_only(type(exc), exc)
    summary = scrub_value(" ".join(line.strip() for line in tb_lines))

    event = scrub_sentry_event(
        {
            "event_id": event_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "level": "error",
            "platform": "python",
            "environment": settings.environment,
            "logger": "projectvetter.api",
            "message": summary,
            "exception": {
                "values": [
                    {
                        "type": type(exc).__name__,
                        "value": summary,
                    }
                ]
            },
            "tags": {
                "http.method": method,
                "http.route": path,
            },
        }
    )

    header = json.dumps({"event_id": event_id, "dsn": settings.sentry_dsn})
    item_header = json.dumps({"type": "event"})
    payload = f"{header}\n{item_header}\n{json.dumps(event)}\n"

    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            res = await client.post(
                envelope_url,
                content=payload.encode("utf-8"),
                headers={
                    "Content-Type": "application/x-sentry-envelope",
                    "X-Sentry-Auth": f"Sentry sentry_version=7, sentry_key={public_key}",
                },
            )
            return res.status_code < 400
    except Exception:
        logger.debug("Sentry envelope delivery skipped due to network error.")
        return False
