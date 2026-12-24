"""Postgres-backed job queue (with an in-memory implementation for tests/local dev).

Jobs are idempotent by `idempotency_key` and retry with exponential backoff up
to `max_attempts`.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from app.schemas.vetting import JobStatus, JobStatusResponse


@dataclass
class JobRecord:
    id: str
    user_id: str
    type: str
    payload: dict[str, Any]
    idempotency_key: str
    status: JobStatus = "pending"
    attempts: int = 0
    max_attempts: int = 3
    run_after: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_error: str | None = None
    result: dict[str, str] | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_response(self) -> JobStatusResponse:
        return JobStatusResponse(
            id=self.id,
            type=self.type,
            status=self.status,
            attempts=self.attempts,
            last_error=self.last_error,
            result=self.result,
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


class JobQueue(Protocol):
    async def enqueue(
        self,
        *,
        user_id: str,
        job_type: str,
        payload: dict[str, Any],
        idempotency_key: str,
        max_attempts: int = 3,
    ) -> JobRecord: ...

    async def get_job(self, user_id: str, job_id: str) -> JobRecord | None: ...

    async def claim_next(self) -> JobRecord | None: ...

    async def mark_completed(self, job_id: str, result: dict[str, str]) -> None: ...

    async def mark_failed(self, job_id: str, error: str) -> None: ...


class InMemoryJobQueue:
    """In-memory job queue enforcing idempotency keys, retries, and user isolation."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._by_key: dict[str, str] = {}

    async def enqueue(
        self,
        *,
        user_id: str,
        job_type: str,
        payload: dict[str, Any],
        idempotency_key: str,
        max_attempts: int = 3,
    ) -> JobRecord:
        existing_id = self._by_key.get(idempotency_key)
        if existing_id and existing_id in self._jobs:
            return self._jobs[existing_id]

        now = datetime.now(UTC)
        job = JobRecord(
            id=str(uuid.uuid4()),
            user_id=user_id,
            type=job_type,
            payload=dict(payload),
            idempotency_key=idempotency_key,
            max_attempts=max_attempts,
            run_after=now,
            created_at=now,
            updated_at=now,
        )
        self._jobs[job.id] = job
        self._by_key[idempotency_key] = job.id
        return job

    async def get_job(self, user_id: str, job_id: str) -> JobRecord | None:
        job = self._jobs.get(job_id)
        if job is None or job.user_id != user_id:
            return None
        return job

    async def claim_next(self) -> JobRecord | None:
        now = datetime.now(UTC)
        candidates = [
            j for j in self._jobs.values() if j.status == "pending" and j.run_after <= now
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda j: (j.run_after, j.created_at))
        job = candidates[0]
        job.status = "running"
        job.attempts += 1
        job.updated_at = now
        return job

    async def mark_completed(self, job_id: str, result: dict[str, str]) -> None:
        job = self._jobs[job_id]
        job.status = "completed"
        job.result = result
        job.last_error = None
        job.updated_at = datetime.now(UTC)

    async def mark_failed(self, job_id: str, error: str) -> None:
        job = self._jobs[job_id]
        now = datetime.now(UTC)
        job.last_error = error[:500]
        job.updated_at = now
        if job.attempts < job.max_attempts:
            backoff_seconds = 2**job.attempts
            job.status = "pending"
            job.run_after = now + timedelta(seconds=backoff_seconds)
        else:
            job.status = "failed"


_in_memory_queue = InMemoryJobQueue()


def get_job_queue() -> JobQueue:
    return _in_memory_queue


def reset_in_memory_queue() -> None:
    global _in_memory_queue
    _in_memory_queue = InMemoryJobQueue()
