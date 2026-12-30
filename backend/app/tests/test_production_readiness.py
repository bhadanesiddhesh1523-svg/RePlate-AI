"""Phase 11 production readiness, rate-limit, seed-guard, and smoke-test verification."""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from scripts.seed_demo import assert_demo_seed_allowed
from scripts.smoke_test import run_smoke_checks

from app.core.config import Settings, get_settings
from app.core.rate_limit import api_general_limiter, auth_ip_limiter, upload_user_limiter
from app.db.session import get_async_engine, get_db_session
from app.main import create_app


@pytest.fixture(autouse=True)
def _reset_phase11_state(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Isolate caches, rate limiters, and DATABASE_URL for offline unit tests."""
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    get_async_engine.cache_clear()
    auth_ip_limiter.reset()
    upload_user_limiter.reset()
    api_general_limiter.reset()
    yield
    get_settings.cache_clear()
    get_async_engine.cache_clear()
    auth_ip_limiter.reset()
    upload_user_limiter.reset()
    api_general_limiter.reset()


def _prod_kwargs() -> dict[str, object]:
    return {
        "APP_ENV": "production",
        "APP_SECRET_KEY": "a" * 32,
        "JWT_SIGNING_KEY": "b" * 32,
        "OTP_HMAC_KEY": "c" * 32,
        "CRON_SECRET": "d" * 32,
        "DATABASE_URL": "postgresql+psycopg://user:pass@ep-demo-pooler.neon.tech/rescuebite?sslmode=require",
        "GOOGLE_CLIENT_ID": "1234567890-abc.apps.googleusercontent.com",
        "FRONTEND_ORIGIN": "https://app.rescuebite.example",
        "BACKEND_ORIGIN": "https://api.rescuebite.example",
        "ALLOW_DEMO_SEED": False,
    }


def test_production_settings_validation() -> None:
    valid = Settings(**_prod_kwargs())  # type: ignore[arg-type]
    assert valid.cors_origins == ["https://app.rescuebite.example"]

    # Reject wildcard CORS
    bad_cors = _prod_kwargs()
    bad_cors["FRONTEND_ORIGIN"] = "*"
    with pytest.raises(ValueError, match="without '\\*'"):
        Settings(**bad_cors)  # type: ignore[arg-type]

    # Reject http:// and localhost in production
    bad_http = _prod_kwargs()
    bad_http["FRONTEND_ORIGIN"] = "http://app.rescuebite.example"
    with pytest.raises(ValueError, match="https://"):
        Settings(**bad_http)  # type: ignore[arg-type]

    bad_local = _prod_kwargs()
    bad_local["BACKEND_ORIGIN"] = "https://localhost:8000"
    with pytest.raises(ValueError, match="localhost"):
        Settings(**bad_local)  # type: ignore[arg-type]

    # Reject missing DATABASE_URL, placeholder GOOGLE_CLIENT_ID, and ALLOW_DEMO_SEED
    bad_db = _prod_kwargs()
    bad_db["DATABASE_URL"] = ""
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(**bad_db)  # type: ignore[arg-type]

    bad_google = _prod_kwargs()
    bad_google["GOOGLE_CLIENT_ID"] = "replace_me"
    with pytest.raises(ValueError, match="GOOGLE_CLIENT_ID"):
        Settings(**bad_google)  # type: ignore[arg-type]

    bad_seed = _prod_kwargs()
    bad_seed["ALLOW_DEMO_SEED"] = True
    with pytest.raises(ValueError, match="ALLOW_DEMO_SEED"):
        Settings(**bad_seed)  # type: ignore[arg-type]


def test_ready_returns_503_in_production_when_db_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for key, val in _prod_kwargs().items():
        monkeypatch.setenv(key, str(val))
    get_settings.cache_clear()
    get_async_engine.cache_clear()

    # Force get_async_engine to simulate unconfigured DB despite env validation
    monkeypatch.setattr("app.api.v1.routes.health.get_async_engine", lambda: None)

    client = TestClient(create_app())
    resp = client.get("/api/v1/ready")
    assert resp.status_code == 503
    assert resp.json()["status"] == "degraded"
    assert resp.headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"


def test_auth_and_general_rate_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MIN", "2")
    monkeypatch.setenv("API_RATE_LIMIT_PER_MIN", "10")
    get_settings.cache_clear()

    app = create_app()

    async def _dummy_db() -> AsyncIterator[Any]:
        yield None

    app.dependency_overrides[get_db_session] = _dummy_db
    client = TestClient(app, raise_server_exceptions=False)
    headers = {"X-Forwarded-For": "203.0.113.42"}

    # Auth IP limit: 2 allowed, 3rd returns 429
    for _ in range(2):
        r = client.post("/api/v1/auth/google", json={"credential": "dummy"}, headers=headers)
        assert r.status_code != 429
    blocked_auth = client.post("/api/v1/auth/google", json={"credential": "dummy"}, headers=headers)
    assert blocked_auth.status_code == 429
    assert blocked_auth.json()["error"]["code"] == "AUTH_RATE_LIMITED"
    assert "Retry-After" in blocked_auth.headers

    # General API limit: /health is exempt, /api/v1/me counts toward 10/min
    api_general_limiter.reset()
    for _ in range(10):
        r = client.get("/api/v1/me", headers=headers)
        assert r.status_code == 401
    blocked_api = client.get("/api/v1/me", headers=headers)
    assert blocked_api.status_code == 429
    assert blocked_api.json()["error"]["code"] == "API_RATE_LIMITED"
    assert client.get("/api/v1/health", headers=headers).status_code == 200


def test_upload_rate_limiter_enforces_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UPLOAD_RATE_LIMIT_PER_MIN", "2")
    get_settings.cache_clear()

    upload_user_limiter.check_and_consume("upload:user-1", 2)
    upload_user_limiter.check_and_consume("upload:user-1", 2)
    with pytest.raises(Exception) as exc_info:
        upload_user_limiter.check_and_consume("upload:user-1", 2)
    assert getattr(exc_info.value, "status_code", None) == 429
    assert getattr(exc_info.value, "code", None) == "UPLOAD_RATE_LIMITED"


def test_seed_demo_refuses_staging_and_production(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in ("production", "staging"):
        monkeypatch.setenv("APP_ENV", env)
        monkeypatch.setenv("ALLOW_DEMO_SEED", "true")
        with pytest.raises(RuntimeError, match="Refusing to run demo seed"):
            assert_demo_seed_allowed()

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("ALLOW_DEMO_SEED", "false")
    with pytest.raises(RuntimeError, match="ALLOW_DEMO_SEED=true"):
        assert_demo_seed_allowed()


def test_smoke_checks_report_failures_honestly_on_unreachable_target() -> None:
    results = run_smoke_checks(
        backend_url="http://127.0.0.1:59999",
        frontend_url="http://127.0.0.1:59998",
        require_https=True,
        timeout_seconds=0.2,
    )
    by_name = {r.name: r for r in results}
    assert by_name["https_urls"].passed is False
    assert by_name["backend_/health"].passed is False
    assert by_name["nextjs_api_rewrite"].passed is False


def test_google_auth_rejects_placeholder_client_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "replace_me")
    get_settings.cache_clear()

    app = create_app()

    async def _dummy_db() -> AsyncIterator[Any]:
        yield None

    app.dependency_overrides[get_db_session] = _dummy_db
    client = TestClient(app)

    resp = client.post("/api/v1/auth/google", json={"credential": "dummy-token"})
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "GOOGLE_AUTH_NOT_CONFIGURED"


def test_demo_snapshot_disabled_in_staging_and_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for env in ("staging", "production"):
        for key, val in _prod_kwargs().items():
            monkeypatch.setenv(key, str(val))
        monkeypatch.setenv("APP_ENV", env)
        get_settings.cache_clear()

        app = create_app()

        async def _dummy_db() -> AsyncIterator[Any]:
            yield None

        app.dependency_overrides[get_db_session] = _dummy_db
        client = TestClient(app)

        resp = client.get("/api/v1/demo/snapshot")
        assert resp.status_code == 404
        assert resp.json()["error"]["code"] == "DEMO_DISABLED"
