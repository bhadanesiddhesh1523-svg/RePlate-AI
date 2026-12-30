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
    """Thread-safe in-memory sliding-window rate limiter keyed by string."""

    def __init__(self, *, window_seconds: int = 60, code: str, message: str) -> None:
        self.window_seconds = window_seconds
        self.code = code
        self.message = message
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check_and_consume(self, key: str, max_requests: int) -> None:
        """Consume one request slot or raise AppError(429) with Retry-After."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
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
    """Extract client IP using X-Forwarded-For when behind a reverse proxy."""
    forwarded = request.headers.get("X-Forwarded-For", "").strip()
    if forwarded:
        first = forwarded.split(",", 1)[0].strip()
        if first:
            return first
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
