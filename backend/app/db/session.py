from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


def normalize_async_url(url: str) -> str:
    """Normalize Postgres URLs to use psycopg3 async driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def _build_connect_args(url: str) -> dict[str, Any]:
    """Disable prepared statement cache if asyncpg is used behind Neon PgBouncer."""
    if "+asyncpg" in url:
        return {"statement_cache_size": 0}
    return {}


@lru_cache(maxsize=1)
def get_async_engine() -> AsyncEngine | None:
    """Create the runtime async engine using the pooled DATABASE_URL."""
    settings = get_settings()
    if not settings.DATABASE_URL:
        return None
    url = normalize_async_url(settings.DATABASE_URL)
    kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
        "connect_args": _build_connect_args(url),
    }
    # Neon's -pooler endpoint uses PgBouncer in transaction mode; keep app pool modest.
    if "-pooler" in url:
        kwargs["pool_size"] = 5
        kwargs["max_overflow"] = 5
    else:
        kwargs["poolclass"] = NullPool
    return create_async_engine(url, **kwargs)


def get_session_factory() -> async_sessionmaker[AsyncSession] | None:
    """Return an async session factory bound to the runtime engine."""
    engine = get_async_engine()
    if engine is None:
        return None
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding an AsyncSession per request."""
    factory = get_session_factory()
    if factory is None:
        raise RuntimeError("DATABASE_URL is not configured")
    async with factory() as session:
        yield session
