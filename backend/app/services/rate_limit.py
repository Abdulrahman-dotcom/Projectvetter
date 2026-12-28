"""Simple sliding-window rate limiter for upload and mutation endpoints."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, status


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self._window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self._max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="You're sending requests too quickly. Please wait a minute and try again.",
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


upload_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
coach_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)
export_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
