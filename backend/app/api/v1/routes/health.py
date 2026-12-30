import asyncio
import time
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_async_engine

router = APIRouter(tags=["health"])

_READY_CACHE_TTL_SECONDS = 30.0
_READY_QUERY_TIMEOUT_PROD_SECONDS = 8.0
_READY_QUERY_TIMEOUT_DEV_SECONDS = 35.0
_ready_cache: tuple[float, Literal["ok", "degraded"], str] | None = None


class HealthResponse(BaseModel):
    """Liveness probe response."""

    status: Literal["ok"]
    service: str
    environment: str
    server_time: datetime


class ReadyResponse(BaseModel):
    """Readiness probe response."""

    status: Literal["ok", "degraded"]
    checks: dict[str, str]
    server_time: datetime


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
async def health() -> HealthResponse:
    """Return liveness status without external dependencies."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="rescuebite-api",
        environment=settings.APP_ENV,
        server_time=datetime.now(UTC),
    )


@router.get("/ready", response_model=ReadyResponse, summary="Readiness check")
async def ready(response: Response) -> ReadyResponse:
    """Verify database connectivity via SELECT 1 with short timeout and brief TTL cache."""
    global _ready_cache
    settings = get_settings()
    engine = get_async_engine()
    if engine is None:
        _ready_cache = None
        if settings.APP_ENV in ("staging", "production"):
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return ReadyResponse(
                status="degraded",
                checks={"database": "not_configured"},
                server_time=datetime.now(UTC),
            )
        return ReadyResponse(
            status="ok",
            checks={"database": "not_configured"},
            server_time=datetime.now(UTC),
        )
    now_mono = time.monotonic()
    if _ready_cache is not None and (now_mono - _ready_cache[0]) < _READY_CACHE_TTL_SECONDS:
        cached_status, cached_db = _ready_cache[1], _ready_cache[2]
        if cached_status == "degraded":
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(
            status=cached_status,
            checks={"database": cached_db},
            server_time=datetime.now(UTC),
        )
    query_timeout = (
        _READY_QUERY_TIMEOUT_PROD_SECONDS
        if settings.APP_ENV in ("staging", "production")
        else _READY_QUERY_TIMEOUT_DEV_SECONDS
    )
    try:
        async def _probe() -> None:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))

        await asyncio.wait_for(_probe(), timeout=query_timeout)
        _ready_cache = (now_mono, "ok", "ok")
        return ReadyResponse(
            status="ok",
            checks={"database": "ok"},
            server_time=datetime.now(UTC),
        )
    except Exception:
        _ready_cache = None
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(
            status="degraded",
            checks={"database": "unreachable"},
            server_time=datetime.now(UTC),
        )
