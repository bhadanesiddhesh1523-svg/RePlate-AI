"""Single-instance sliding-window rate limiters (ARCHITECTURE.md §16).

Caveat: In-memory counters are per-process/per-instance. If scaled beyond one
backend worker or instance, move buckets to a shared Redis/PostgreSQL store.
"""

import time
from collections import deque
from threading import Lock
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import get_settings
from app.core.deps import ACCESS_COOKIE_NAME, get_current_user
from app.core.errors import AppError
from app.core.security import decode_access_token
from app.models.identity import User


class SlidingWindowLimiter:
    """Thread-safe in-memory sliding-window rate limiter with bounded key eviction."""

    def __init__(
        self,
        *,
        window_seconds: int = 60,
        code: str,
        message: str,
        max_keys: int = 10_000,
    ) -> None:
        self.window_seconds = window_seconds
        self.code = code
        self.message = message
        self.max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()
        self._ops = 0

    def _prune_stale_locked(self, cutoff: float, *, max_after_prune: int) -> None:
        stale_keys = [k for k, dq in self._hits.items() if not dq or dq[-1] <= cutoff]
        for k in stale_keys:
            self._hits.pop(k, None)
        if len(self._hits) > max_after_prune:
            # Drop oldest-active keys first to cap memory under high churn.
            oldest = sorted(
                self._hits.items(),
                key=lambda item: item[1][-1] if item[1] else 0.0,
            )
            for k, _ in oldest[: len(self._hits) - max_after_prune]:
                self._hits.pop(k, None)

    def check_and_consume(self, key: str, max_requests: int) -> None:
        """Consume one request slot or raise AppError(429) with Retry-After."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            self._ops += 1
            is_new = key not in self._hits
            if self._ops % 256 == 0 or (is_new and len(self._hits) >= self.max_keys):
                target = max(0, self.max_keys - 1) if is_new else self.max_keys
                self._prune_stale_locked(cutoff, max_after_prune=target)
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                raise AppError(
                    code=self.code,
                    message=self.message,
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        """Clear all recorded request buckets (used in tests)."""
        with self._lock:
            self._hits.clear()
            self._ops = 0


auth_ip_limiter = SlidingWindowLimiter(
    window_seconds=60,
    code="AUTH_RATE_LIMITED",
    message="Too many authentication attempts. Please wait a minute before retrying.",
)

upload_user_limiter = SlidingWindowLimiter(
    window_seconds=60,
    code="UPLOAD_RATE_LIMITED",
    message="Too many upload requests. Please wait a minute before retrying.",
)

api_general_limiter = SlidingWindowLimiter(
    window_seconds=60,
    code="API_RATE_LIMITED",
    message="Too many requests. Please slow down and retry shortly.",
)

geocode_user_limiter = SlidingWindowLimiter(
    window_seconds=60,
    code="GEOCODE_RATE_LIMITED",
    message="Too many geocoding lookups. Please wait a minute before retrying.",
)


def extract_client_ip(request: Request) -> str:
    """Extract client IP; only trust X-Forwarded-For when TRUST_PROXY_HEADERS is enabled."""
    settings = get_settings()
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("X-Forwarded-For", "").strip()
        if forwarded:
            # Prefer the rightmost hop appended by the immediate trusted reverse proxy.
            hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
            if hops:
                return hops[-1]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def extract_general_rate_limit_key(request: Request) -> str:
    """Key general API rate limits by verified user ID when present, else client IP."""
    token = request.cookies.get(ACCESS_COOKIE_NAME)
    if token:
        try:
            user_id = decode_access_token(token)
            return f"user:{user_id}"
        except Exception:
            pass
    return f"ip:{extract_client_ip(request)}"


async def rate_limit_auth_ip(request: Request) -> None:
    """Enforce 10/min/IP limit on authentication endpoints."""
    settings = get_settings()
    auth_ip_limiter.check_and_consume(
        f"auth:{extract_client_ip(request)}",
        settings.AUTH_RATE_LIMIT_PER_MIN,
    )


async def rate_limit_upload_user(
    user: Annotated[User, Depends(get_current_user)],
) -> None:
    """Enforce 10/min/user limit on upload registration endpoints."""
    settings = get_settings()
    upload_user_limiter.check_and_consume(
        f"upload:{user.id}",
        settings.UPLOAD_RATE_LIMIT_PER_MIN,
    )


async def rate_limit_geocode_user(
    user: Annotated[User, Depends(get_current_user)],
) -> None:
    """Enforce 10/min/user limit on geocoding endpoint to respect upstream policy."""
    settings = get_settings()
    geocode_user_limiter.check_and_consume(
        f"geocode:{user.id}",
        settings.UPLOAD_RATE_LIMIT_PER_MIN,
    )
