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
