"""In-memory per-user sliding-window rate limiter for AI endpoints (20/min/user)."""

import time
import uuid
from collections import deque
from threading import Lock

from app.core.errors import AppError


class UserSlidingWindowLimiter:
    """Single-instance sliding-window rate limiter with bounded key eviction."""

    def __init__(self, window_seconds: int = 60, max_keys: int = 10_000) -> None:
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._hits: dict[uuid.UUID, deque[float]] = {}
        self._lock = Lock()
        self._ops = 0

    def _prune_stale_locked(self, cutoff: float, *, max_after_prune: int) -> None:
        stale_keys = [k for k, dq in self._hits.items() if not dq or dq[-1] <= cutoff]
        for k in stale_keys:
            self._hits.pop(k, None)
        if len(self._hits) > max_after_prune:
            oldest = sorted(
                self._hits.items(),
                key=lambda item: item[1][-1] if item[1] else 0.0,
            )
            for k, _ in oldest[: len(self._hits) - max_after_prune]:
                self._hits.pop(k, None)

    def check_and_consume(self, user_id: uuid.UUID, max_requests: int) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            self._ops += 1
            is_new = user_id not in self._hits
            if self._ops % 256 == 0 or (is_new and len(self._hits) >= self.max_keys):
                target = max(0, self.max_keys - 1) if is_new else self.max_keys
                self._prune_stale_locked(cutoff, max_after_prune=target)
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
            self._ops = 0


ai_rate_limiter = UserSlidingWindowLimiter(window_seconds=60)
