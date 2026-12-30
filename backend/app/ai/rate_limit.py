"""In-memory per-user sliding-window rate limiter for AI endpoints (20/min/user)."""

import time
import uuid
from collections import deque
from threading import Lock

from app.core.errors import AppError


class UserSlidingWindowLimiter:
    """Single-instance sliding-window rate limiter (documented in ARCHITECTURE.md §16)."""

    def __init__(self, window_seconds: int = 60) -> None:
        self.window_seconds = window_seconds
        self._hits: dict[uuid.UUID, deque[float]] = {}
        self._lock = Lock()

    def check_and_consume(self, user_id: uuid.UUID, max_requests: int) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits.setdefault(user_id, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                raise AppError(
                    code="AI_RATE_LIMITED",
                    message="Too many AI requests. Please retry shortly or fill fields manually.",
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


ai_rate_limiter = UserSlidingWindowLimiter(window_seconds=60)
