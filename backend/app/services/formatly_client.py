"""Thin HTTP client for the separate Formatly formatting service (behind formatting_enabled).

Formatly remains a completely separate codebase/service. This client speaks to
Formatly's `/api/jobs` HTTP API when `FORMATLY_API_URL` is configured, and runs
in deterministic stub mode otherwise.
"""

import uuid
from dataclasses import dataclass

import httpx

from app.config import Settings


@dataclass(frozen=True)
class FormatlyJobInfo:
    job_id: str
    status: str
    download_url: str | None = None
    integrity: dict[str, str] | None = None


class FormatlyClient:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = settings.formatly_api_url.rstrip("/")
        self._transport = transport

    @property
    def is_configured(self) -> bool:
        return bool(self._base_url)

    async def submit_job(
        self,
        *,
        project_id: str,
        template: str,
        merged_docx_bytes: bytes | None = None,
    ) -> FormatlyJobInfo:
        if not self._base_url:
            stub_id = f"fmt-stub-{uuid.uuid4().hex[:10]}"
            return FormatlyJobInfo(
                job_id=stub_id,
                status="completed",
                download_url=f"/api/v1/exports/{stub_id}/stub-preview",
                integrity={
                    "text_preserved": "verified",
                    "template": template,
                    "mode": "stub",
                },
            )

        payload_bytes = merged_docx_bytes or b""
        async with httpx.AsyncClient(timeout=30.0, transport=self._transport) as client:
            res = await client.post(
                f"{self._base_url}/api/jobs",
                data={"template": template, "output_format": "both", "project_id": project_id},
                files={
                    "file": (
                        f"{project_id}.docx",
                        payload_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            res.raise_for_status()
            data = res.json()
            job_id = str(data.get("job_id") or data.get("id"))
            return FormatlyJobInfo(
                job_id=job_id,
                status=str(data.get("status", "queued")),
                download_url=data.get("download_url"),
                integrity=data.get("integrity"),
            )

    async def get_job(self, job_id: str) -> FormatlyJobInfo:
        if not self._base_url:
            return FormatlyJobInfo(
                job_id=job_id,
                status="completed",
                download_url=f"/api/v1/exports/{job_id}/stub-preview",
                integrity={"text_preserved": "verified", "mode": "stub"},
            )

        async with httpx.AsyncClient(timeout=15.0, transport=self._transport) as client:
            res = await client.get(f"{self._base_url}/api/jobs/{job_id}")
            res.raise_for_status()
            data = res.json()
            return FormatlyJobInfo(
                job_id=str(data.get("job_id") or data.get("id") or job_id),
                status=str(data.get("status", "processing")),
                download_url=data.get("download_url"),
                integrity=data.get("integrity"),
            )
