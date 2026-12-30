import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import get_settings
from app.core.errors import AppError, ErrorDetail, ErrorEnvelope
from app.core.logging import request_id_ctx
from app.core.rate_limit import api_general_limiter, extract_general_rate_limit_key

access_logger = logging.getLogger("rescuebite.access")

_VALID_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._\-]{1,64}$")

_RATE_LIMIT_EXEMPT_PATHS = frozenset({
    "/health",
    "/ready",
    "/api/v1/health",
    "/api/v1/ready",
})


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Attach sanitized request ID, security headers, access log, and rate limit."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_id = request.headers.get("X-Request-ID", "").strip()
        req_id = incoming_id if _VALID_REQUEST_ID_RE.match(incoming_id) else str(uuid.uuid4())
        token = request_id_ctx.set(req_id)
        settings = get_settings()
        started = time.monotonic()
        status_code = 500
        try:
            path = request.url.path
            if (
                request.method != "OPTIONS"
                and path.startswith("/api/v1/")
                and path not in _RATE_LIMIT_EXEMPT_PATHS
                and not path.startswith("/api/v1/internal/jobs/")
            ):
                try:
                    api_general_limiter.check_and_consume(
                        extract_general_rate_limit_key(request),
                        settings.API_RATE_LIMIT_PER_MIN,
                    )
                except AppError as exc:
                    body = ErrorEnvelope(
                        error=ErrorDetail(
                            code=exc.code,
                            message=exc.message,
                            details=exc.details,
                            request_id=req_id,
                        )
                    )
                    err_response = JSONResponse(
                        status_code=exc.status_code,
                        content=body.model_dump(),
                        headers=exc.headers or None,
                    )
                    status_code = err_response.status_code
                    _apply_security_headers(err_response, settings.APP_ENV, req_id)
                    return err_response
            response = await call_next(request)
            status_code = response.status_code
        finally:
            duration_ms = round((time.monotonic() - started) * 1000.0, 2)
            access_logger.info(
                "%s %s -> %d (%.2fms)",
                request.method,
                request.url.path,
                status_code,
                duration_ms,
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
            request_id_ctx.reset(token)
        _apply_security_headers(response, settings.APP_ENV, req_id)
        return response


def _apply_security_headers(response: Response, app_env: str, req_id: str) -> None:
    """Set baseline HTTP security headers and trace ID on every response."""
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if app_env in ("staging", "production"):
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
