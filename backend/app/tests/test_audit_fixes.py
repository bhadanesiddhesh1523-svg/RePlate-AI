"""Regression tests for Phase 2-7 audit fixes (security, rate limits, pagination, validation)."""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
import requests
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request

from app.ai.rate_limit import UserSlidingWindowLimiter
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.rate_limit import (
    SlidingWindowLimiter,
    api_general_limiter,
    auth_ip_limiter,
    extract_client_ip,
)
from app.main import create_app
from app.schemas.organization import MeUpdateRequest
from app.services.geo_service import _GEOCODE_CACHE, geocode_address


@pytest.fixture(autouse=True)
def _reset_state() -> Iterator[None]:
    get_settings.cache_clear()
    api_general_limiter.reset()
    auth_ip_limiter.reset()
    _GEOCODE_CACHE.clear()
    yield
    get_settings.cache_clear()
    api_general_limiter.reset()
    auth_ip_limiter.reset()
    _GEOCODE_CACHE.clear()


def _make_request(*, client_host: str, xff: str | None = None) -> Request:
    headers: list[tuple[bytes, bytes]] = []
    if xff is not None:
        headers.append((b"x-forwarded-for", xff.encode("latin-1")))
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/health",
        "headers": headers,
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_xff_ignored_by_default_and_uses_rightmost_hop_when_trusted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    req = _make_request(client_host="203.0.113.10", xff="1.2.3.4, 198.51.100.7")

    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")
    get_settings.cache_clear()
    assert extract_client_ip(req) == "203.0.113.10"

    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()
    assert extract_client_ip(req) == "198.51.100.7"


def test_rate_limiter_bounds_memory_under_key_churn() -> None:
    limiter = SlidingWindowLimiter(
        window_seconds=60,
        code="TEST_LIMIT",
        message="Limited",
        max_keys=50,
    )
    for i in range(120):
        limiter.check_and_consume(f"ip:{i}", max_requests=10)
    assert len(limiter._hits) <= 50

    ai_limiter = UserSlidingWindowLimiter(window_seconds=60, max_keys=40)
    for _ in range(90):
        ai_limiter.check_and_consume(uuid.uuid4(), max_requests=10)
    assert len(ai_limiter._hits) <= 40


def test_swagger_and_openapi_disabled_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_SECRET_KEY", "a" * 32)
    monkeypatch.setenv("JWT_SIGNING_KEY", "b" * 32)
    monkeypatch.setenv("OTP_HMAC_KEY", "c" * 32)
    monkeypatch.setenv("CRON_SECRET", "d" * 32)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@ep.neon.tech/db?sslmode=require")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "123456.apps.googleusercontent.com")
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://app.rescuebite.example")
    monkeypatch.setenv("BACKEND_ORIGIN", "https://api.rescuebite.example")
    monkeypatch.setenv("ALLOW_DEMO_SEED", "false")
    get_settings.cache_clear()

    client = TestClient(create_app())
    for path in ("/docs", "/openapi.json", "/api/v1/docs", "/api/v1/openapi.json"):
        assert client.get(path).status_code == 404, f"{path} should be disabled in production"


def test_google_login_blocks_disallowed_origin() -> None:
    client = TestClient(create_app())
    res = client.post(
        "/api/v1/auth/google",
        headers={"Origin": "https://evil.example"},
        json={"credential": "dummy-google-token-value"},
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"


def test_me_update_rejects_whitespace_only_display_name() -> None:
    with pytest.raises(ValidationError):
        MeUpdateRequest(display_name="   ")
    ok = MeUpdateRequest(display_name="  Asha Kitchen  ")
    assert ok.display_name == "Asha Kitchen"


def test_geocode_upstream_error_returns_502_not_500() -> None:
    settings = Settings(GEOCODING_PROVIDER="nominatim")
    with patch("app.services.geo_service.requests.get") as mock_get:
        mock_get.side_effect = requests.ConnectionError("upstream down")
        with pytest.raises(AppError) as exc_info:
            geocode_address(query="Nashik College Road", settings=settings)
        assert exc_info.value.status_code == 502
        assert exc_info.value.code == "GEOCODING_UPSTREAM_ERROR"


def test_geocode_cache_returns_coarse_coords_and_reuses_entry() -> None:
    settings = Settings(GEOCODING_PROVIDER="nominatim")
    fake_resp = MagicMock()
    fake_resp.raise_for_status.return_value = None
    fake_resp.json.return_value = [
        {"lat": "19.997512", "lon": "73.789812", "display_name": "Nashik"}
    ]
    with patch("app.services.geo_service.requests.get", return_value=fake_resp) as mock_get:
        query = f"Nashik Test {datetime.now(UTC).timestamp()}"
        first = geocode_address(query=query, settings=settings)
        assert first.geocoding_configured is True
        assert first.public_lat is not None and first.public_lon is not None
        second = geocode_address(query=query, settings=settings)
        assert second.public_lat == first.public_lat
        assert mock_get.call_count == 1


def test_escalation_policy_rejects_booleans() -> None:
    from app.policies.escalation import DEFAULT_ESCALATION_POLICY, merge_escalation_policy

    merged = merge_escalation_policy({"stalled_request_minutes": True})
    assert merged["stalled_request_minutes"] == DEFAULT_ESCALATION_POLICY["stalled_request_minutes"]


def test_upload_scanner_catches_trailing_polyglot_after_4kb() -> None:
    from app.policies.upload_security import scan_uploaded_bytes

    payload = b"\x89PNG\r\n\x1a\n" + (b"\x00" * 5000) + b"<script>alert(1)</script>"
    result = scan_uploaded_bytes(
        data=payload,
        declared_content_type="image/png",
        expected_size_bytes=len(payload),
    )
    assert result.safe is False
    assert result.reason is not None and "markup" in result.reason.lower()


def test_presigned_upload_rejects_http_endpoint_in_production() -> None:
    from app.services.storage_service import generate_presigned_put

    settings = Settings(
        APP_ENV="production",
        APP_SECRET_KEY="a" * 32,
        JWT_SIGNING_KEY="b" * 32,
        OTP_HMAC_KEY="c" * 32,
        CRON_SECRET="d" * 32,
        DATABASE_URL="postgresql+psycopg://u:p@ep.neon.tech/db?sslmode=require",
        GOOGLE_CLIENT_ID="123456.apps.googleusercontent.com",
        FRONTEND_ORIGIN="https://app.rescuebite.example",
        BACKEND_ORIGIN="https://api.rescuebite.example",
        ALLOW_DEMO_SEED=False,
        OBJECT_STORAGE_PROVIDER="r2",
        OBJECT_STORAGE_CREDENTIALS="ak:sk",
        OBJECT_STORAGE_ENDPOINT="http://insecure-storage.example",
        OBJECT_STORAGE_BUCKET="rescuebite",
    )
    presigned = generate_presigned_put(
        settings=settings,
        storage_key="food-images/test.png",
        content_type="image/png",
    )
    assert presigned.storage_configured is False
    assert presigned.upload_url is None


def test_auth_config_endpoint_never_leaks_client_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "replace_me")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "super-secret-oauth-value-123456")
    get_settings.cache_clear()
    client = TestClient(create_app())

    unconf = client.get("/api/v1/auth/config")
    assert unconf.status_code == 200
    assert unconf.json() == {"google_enabled": False, "google_client_id": None}
    assert "super-secret-oauth-value" not in unconf.text

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "1234567890-abc.apps.googleusercontent.com")
    get_settings.cache_clear()
    conf = client.get("/api/v1/auth/config")
    assert conf.status_code == 200
    assert conf.json() == {
        "google_enabled": True,
        "google_client_id": "1234567890-abc.apps.googleusercontent.com",
    }
    assert "super-secret-oauth-value" not in conf.text


def test_jwt_secret_key_alias_supported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SIGNING_KEY", raising=False)
    monkeypatch.setenv("JWT_SECRET_KEY", "s" * 40)
    settings = Settings(_env_file=None)
    assert settings.JWT_SIGNING_KEY == "s" * 40

    explicit = Settings(
        _env_file=None,
        JWT_SIGNING_KEY="k" * 40,
    )
    assert explicit.JWT_SIGNING_KEY == "k" * 40


@pytest.mark.anyio
async def test_google_auth_rejects_conflicting_google_sub_for_existing_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.services.auth_service import AuthService

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "1234567890-abc.apps.googleusercontent.com")
    get_settings.cache_clear()

    existing_user = SimpleNamespace(
        id=uuid.uuid4(),
        email="owner@example.org",
        display_name="Owner",
        avatar_url=None,
        status="active",
        last_login_at=None,
    )
    existing_google = SimpleNamespace(provider="google", provider_subject="original-sub")

    fake_session = MagicMock()
    svc = AuthService(
        fake_session,
        google_verifier=lambda _cred, _cid: {
            "sub": "different-attacker-sub",
            "email": "owner@example.org",
            "email_verified": True,
            "name": "Owner",
        },
    )
    svc.repo.get_account_by_provider = AsyncMock(return_value=None)  # type: ignore[method-assign]
    svc.repo.get_user_by_email = AsyncMock(return_value=existing_user)  # type: ignore[method-assign]
    svc.repo.get_account_by_user_and_provider = AsyncMock(  # type: ignore[method-assign]
        return_value=existing_google
    )

    with pytest.raises(AppError) as exc_info:
        await svc.sign_in_with_google("valid-token-value-12345")
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "ACCOUNT_PROVIDER_CONFLICT"


@pytest.mark.anyio
async def test_google_auth_recovers_from_concurrent_integrity_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from sqlalchemy.exc import IntegrityError

    from app.services.auth_service import AuthService

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "1234567890-abc.apps.googleusercontent.com")
    get_settings.cache_clear()

    uid = uuid.uuid4()
    raced_account = SimpleNamespace(user_id=uid, provider="google", provider_subject="race-sub")
    raced_user = SimpleNamespace(
        id=uid,
        email="race@example.org",
        display_name="Race User",
        avatar_url=None,
        preferred_language="en",
        is_platform_admin=False,
        status="active",
        last_login_at=None,
    )

    fake_session = MagicMock()
    fake_session.rollback = AsyncMock()
    fake_session.commit = AsyncMock()

    svc = AuthService(
        fake_session,
        google_verifier=lambda _cred, _cid: {
            "sub": "race-sub",
            "email": "race@example.org",
            "email_verified": True,
            "name": "Race User",
        },
    )
    svc.repo.get_account_by_provider = AsyncMock(  # type: ignore[method-assign]
        side_effect=[None, raced_account]
    )
    svc.repo.get_user_by_email = AsyncMock(return_value=None)  # type: ignore[method-assign]
    svc.repo.create_user_with_google = AsyncMock(  # type: ignore[method-assign]
        side_effect=IntegrityError("INSERT", {}, Exception("duplicate key"))
    )
    svc.repo.get_user_by_id = AsyncMock(return_value=raced_user)  # type: ignore[method-assign]
    svc.repo.create_refresh_session = AsyncMock()  # type: ignore[method-assign]
    svc.repo.list_active_memberships = AsyncMock(return_value=[])  # type: ignore[method-assign]
    svc.repo.get_volunteer_profile = AsyncMock(return_value=None)  # type: ignore[method-assign]

    auth_resp, access_token, raw_refresh = await svc.sign_in_with_google("valid-token-value-12345")
    assert auth_resp.user.email == "race@example.org"
    assert access_token
    assert raw_refresh
    fake_session.rollback.assert_awaited_once()
    fake_session.commit.assert_awaited_once()
