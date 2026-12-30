"""Phase 10 security, error-envelope, mass-assignment, redaction, and state-machine tests."""

import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.ai.schemas import AiChatRequest, ExplainMatchRequest, ListingAssistRequest
from app.core.config import Settings, get_settings
from app.core.deps import CSRF_COOKIE_NAME, get_current_user, require_admin
from app.core.logging import redact_sensitive
from app.core.rate_limit import api_general_limiter, auth_ip_limiter, geocode_user_limiter
from app.db.session import get_db_session
from app.main import create_app
from app.models.identity import User
from app.policies.allocation import (
    ALLOWED_ALLOCATION_TRANSITIONS,
    ALLOWED_REQUEST_TRANSITIONS,
    can_transition_allocation,
    can_transition_request,
)
from app.policies.delivery import ALLOWED_DELIVERY_TRANSITIONS, can_transition_delivery
from app.policies.escalation import (
    ALLOWED_INCIDENT_TRANSITIONS,
    can_transition_incident_status,
)
from app.policies.listings import (
    ALLOWED_LISTING_TRANSITIONS,
    can_transition_listing_status,
    validate_food_image,
)
from app.policies.verification import (
    ALLOWED_ORG_TRANSITIONS,
    ALLOWED_VOLUNTEER_TRANSITIONS,
    can_transition_org_status,
    can_transition_volunteer_status,
    validate_verification_document,
)
from app.schemas.admin import AdminDecisionRequest
from app.schemas.allocation import (
    AllocationReleaseRequest,
    DonationRequestAccept,
    DonationRequestCreate,
)
from app.schemas.auth import GoogleAuthRequest
from app.schemas.delivery import (
    DeliveryAssignRequest,
    DeliveryCreateRequest,
    DeliveryVerifyHandoverRequest,
)
from app.schemas.donation import DonationCreateRequest, DonationUpdateRequest, FoodSafetyCreate
from app.schemas.organization import (
    MeUpdateRequest,
    OrganizationCreateRequest,
    OrganizationUpdateRequest,
)
from app.schemas.phase9 import IncidentCreateRequest, IncidentResolveRequest


@pytest.fixture(autouse=True)
def _reset_limiters() -> Iterator[None]:
    api_general_limiter.reset()
    auth_ip_limiter.reset()
    geocode_user_limiter.reset()
    get_settings.cache_clear()
    yield
    api_general_limiter.reset()
    auth_ip_limiter.reset()
    geocode_user_limiter.reset()
    get_settings.cache_clear()


def _fake_user(*, is_admin: bool = False) -> User:
    return User(
        id=uuid.uuid4(),
        email="tester@demo.local",
        display_name="Demo Tester",
        status="active",
        preferred_language="en",
        is_platform_admin=is_admin,
    )


def test_error_envelopes_404_405_422_and_500() -> None:
    app = create_app()

    @app.get("/api/v1/_boom_test")
    async def _boom() -> None:
        raise RuntimeError("sensitive internal trace secret=supersecret")

    client = TestClient(app, raise_server_exceptions=False)

    r404 = client.get("/api/v1/does-not-exist")
    assert r404.status_code == 404
    assert r404.json()["error"]["code"] == "HTTP_404"
    assert r404.json()["error"]["request_id"]

    r405 = client.delete("/api/v1/health")
    assert r405.status_code == 405
    assert r405.json()["error"]["code"] == "HTTP_405"

    r422 = client.post("/api/v1/auth/google", json={"credential": "short"})
    assert r422.status_code == 422
    assert r422.json()["error"]["code"] == "VALIDATION_ERROR"

    r500 = client.get("/api/v1/_boom_test")
    assert r500.status_code == 500
    body500 = r500.json()
    assert body500["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "supersecret" not in r500.text
    assert "Traceback" not in r500.text


def test_request_id_sanitization_and_security_headers() -> None:
    client = TestClient(create_app())
    dirty = "bad\r\nX-Injected: yes<script>"
    resp = client.get("/api/v1/health", headers={"X-Request-ID": dirty})
    assert resp.status_code == 200
    rid = resp.headers["X-Request-ID"]
    assert rid != dirty
    assert "\r" not in rid and "\n" not in rid and "<" not in rid
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_log_redaction_strips_secrets_tokens_and_db_passwords() -> None:
    raw = (
        "Authorization: Bearer abc.def.ghi "
        "token=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.sig123456 "
        "rb_refresh=secret_refresh_val "
        "gsk_1234567890abcdefghij "
        "postgresql://admin:MyDbPass99@ep-test.neon.tech/db?sslmode=require"
    )
    redacted = redact_sensitive(raw)
    assert "abc.def.ghi" not in redacted
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "secret_refresh_val" not in redacted
    assert "gsk_1234567890abcdefghij" not in redacted
    assert "MyDbPass99" not in redacted
    assert "[REDACTED" in redacted


def test_csrf_and_origin_enforcement() -> None:
    app = create_app()
    user = _fake_user()

    async def _dummy_user() -> User:
        return user

    async def _dummy_db() -> AsyncIterator[Any]:
        yield None

    app.dependency_overrides[get_current_user] = _dummy_user
    app.dependency_overrides[get_db_session] = _dummy_db
    client = TestClient(app)

    # Disallowed Origin rejected even with matching CSRF token
    client.cookies.set(CSRF_COOKIE_NAME, "csrf-token-123")
    r_bad_origin = client.post(
        "/api/v1/geo/geocode",
        json={"query": "Nashik"},
        headers={
            "Origin": "https://evil.example.com",
            "X-CSRF-Token": "csrf-token-123",
        },
    )
    assert r_bad_origin.status_code == 403
    assert r_bad_origin.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"

    # Missing CSRF rejected
    r_no_csrf = client.post(
        "/api/v1/geo/geocode",
        json={"query": "Nashik"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert r_no_csrf.status_code == 403
    assert r_no_csrf.json()["error"]["code"] == "CSRF_INVALID"

    # Valid Origin + matching CSRF succeeds
    r_ok = client.post(
        "/api/v1/geo/geocode",
        json={"query": "Nashik"},
        headers={
            "Origin": "http://localhost:3000",
            "X-CSRF-Token": "csrf-token-123",
        },
    )
    assert r_ok.status_code == 200


def test_geocode_rate_limit_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UPLOAD_RATE_LIMIT_PER_MIN", "2")
    get_settings.cache_clear()
    app = create_app()
    user = _fake_user()

    async def _dummy_user() -> User:
        return user

    app.dependency_overrides[get_current_user] = _dummy_user
    client = TestClient(app)
    client.cookies.set(CSRF_COOKIE_NAME, "csrf-geo")
    headers = {"X-CSRF-Token": "csrf-geo"}

    assert (
        client.post("/api/v1/geo/geocode", json={"query": "Nashik"}, headers=headers).status_code
        == 200
    )
    assert (
        client.post("/api/v1/geo/geocode", json={"query": "Pune"}, headers=headers).status_code
        == 200
    )
    blocked = client.post("/api/v1/geo/geocode", json={"query": "Mumbai"}, headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "GEOCODE_RATE_LIMITED"
    assert "Retry-After" in blocked.headers


def test_admin_config_key_allowlist() -> None:
    app = create_app()
    admin = _fake_user(is_admin=True)

    async def _dummy_admin() -> User:
        return admin

    async def _dummy_db() -> AsyncIterator[Any]:
        yield None

    app.dependency_overrides[require_admin] = _dummy_admin
    app.dependency_overrides[get_db_session] = _dummy_db
    client = TestClient(app)
    client.cookies.set(CSRF_COOKIE_NAME, "csrf-admin")

    r_get = client.get("/api/v1/admin/config/evil_key")
    assert r_get.status_code == 422
    assert r_get.json()["error"]["code"] == "INVALID_CONFIG_KEY"

    r_put = client.put(
        "/api/v1/admin/config/evil_key",
        json={"value": {"x": 1}},
        headers={"X-CSRF-Token": "csrf-admin"},
    )
    assert r_put.status_code == 422
    assert r_put.json()["error"]["code"] == "INVALID_CONFIG_KEY"


def test_mass_assignment_rejected_across_write_schemas() -> None:
    now = datetime.now(UTC)
    oid = uuid.uuid4()
    uid = uuid.uuid4()

    cases: list[tuple[type[Any], dict[str, Any]]] = [
        (GoogleAuthRequest, {"credential": "x" * 20, "is_platform_admin": True}),
        (MeUpdateRequest, {"display_name": "Ok", "is_platform_admin": True}),
        (
            OrganizationCreateRequest,
            {
                "type": "ngo",
                "legal_name": "Demo NGO",
                "display_name": "Demo NGO",
                "address_line": "123 St",
                "city": "Nashik",
                "state": "MH",
                "postal_code": "422001",
                "verification_status": "approved",
            },
        ),
        (
            OrganizationUpdateRequest,
            {"display_name": "New Name", "verification_status": "approved"},
        ),
        (
            DonationCreateRequest,
            {
                "donor_org_id": oid,
                "title": "Cooked Rice",
                "category": "cooked_meal",
                "diet_type": "Veg",
                "quantity_total": Decimal("10"),
                "unit": "kg",
                "prepared_at": now - timedelta(minutes=30),
                "pickup_start_at": now + timedelta(minutes=10),
                "pickup_end_at": now + timedelta(hours=2),
                "declared_last_consumption_at": now + timedelta(hours=4),
                "safety": FoodSafetyCreate(
                    food_source="Kitchen",
                    storage_condition="Covered",
                    handling_declaration=True,
                ).model_dump(),
                "lifecycle_status": "published",
            },
        ),
        (DonationUpdateRequest, {"title": "New Title", "quantity_available": 999}),
        (DonationRequestCreate, {"ngo_org_id": oid, "requested_quantity": 5, "status": "accepted"}),
        (DonationRequestAccept, {"allocated_quantity": 5, "listing_id": oid}),
        (AllocationReleaseRequest, {"reason": "Cannot collect", "status": "distributed"}),
        (DeliveryCreateRequest, {"allocation_id": oid, "status": "completed"}),
        (DeliveryAssignRequest, {"volunteer_id": uid, "status": "pickup_verified"}),
        (DeliveryVerifyHandoverRequest, {"otp_code": "123456", "attempts": 0}),
        (
            IncidentCreateRequest,
            {
                "listing_id": oid,
                "category": "other",
                "description": "Valid desc",
                "status": "resolved",
            },
        ),
        (
            IncidentResolveRequest,
            {"status": "resolved", "resolution_note": "Done", "resolved_by": uid},
        ),
        (AdminDecisionRequest, {"note": "ok", "verification_status": "approved"}),
        (AiChatRequest, {"message": "hello", "is_platform_admin": True}),
        (
            ListingAssistRequest,
            {"notes": "10 kg rice", "declared_last_consumption_at": now.isoformat()},
        ),
        (ExplainMatchRequest, {"listing_id": oid, "score": 1.0}),
    ]

    for model_cls, bad_payload in cases:
        with pytest.raises(ValidationError):
            model_cls.model_validate(bad_payload)


def test_upload_validation_rejects_dangerous_and_oversized_files() -> None:
    for bad_mime in (
        "text/html",
        "image/svg+xml",
        "application/javascript",
        "application/x-msdownload",
    ):
        ok_img, _ = validate_food_image(bad_mime, 1024)
        assert not ok_img
        ok_doc, _ = validate_verification_document(bad_mime, 1024)
        assert not ok_doc

    assert not validate_food_image("image/jpeg", 0)[0]
    assert not validate_food_image("image/jpeg", 5 * 1024 * 1024 + 1)[0]
    assert validate_food_image("image/webp", 5 * 1024 * 1024)[0]

    assert not validate_verification_document("application/pdf", 0)[0]
    assert not validate_verification_document("application/pdf", 10 * 1024 * 1024 + 1)[0]
    assert validate_verification_document("application/pdf", 10 * 1024 * 1024)[0]


def test_config_rejects_weak_secrets_and_insecure_jwt_algorithm() -> None:
    base = {
        "APP_ENV": "production",
        "APP_SECRET_KEY": "a" * 32,
        "JWT_SIGNING_KEY": "b" * 32,
        "OTP_HMAC_KEY": "c" * 32,
        "CRON_SECRET": "d" * 32,
        "DATABASE_URL": "postgresql+psycopg://u:p@ep-demo-pooler.neon.tech/db?sslmode=require",
        "GOOGLE_CLIENT_ID": "123.apps.googleusercontent.com",
        "FRONTEND_ORIGIN": "https://app.rescuebite.example",
        "BACKEND_ORIGIN": "https://api.rescuebite.example",
    }

    with pytest.raises(ValidationError):
        Settings(**{**base, "JWT_ALGORITHM": "none"})  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="JWT_SIGNING_KEY"):
        Settings(**{**base, "JWT_SIGNING_KEY": "short_non_placeholder"})  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="OTP_HMAC_KEY"):
        Settings(**{**base, "OTP_HMAC_KEY": "tinykey1"})  # type: ignore[arg-type]


def test_exhaustive_state_machine_transition_matrices() -> None:
    machines = [
        (ALLOWED_LISTING_TRANSITIONS, can_transition_listing_status),
        (ALLOWED_REQUEST_TRANSITIONS, can_transition_request),
        (ALLOWED_ALLOCATION_TRANSITIONS, can_transition_allocation),
        (ALLOWED_DELIVERY_TRANSITIONS, can_transition_delivery),
        (ALLOWED_ORG_TRANSITIONS, can_transition_org_status),
        (ALLOWED_VOLUNTEER_TRANSITIONS, can_transition_volunteer_status),
        (ALLOWED_INCIDENT_TRANSITIONS, can_transition_incident_status),
    ]
    for matrix, fn in machines:
        all_states = set(matrix.keys()) | {s for vals in matrix.values() for s in vals}
        for src in all_states:
            allowed = matrix.get(src, frozenset())
            for dst in all_states:
                assert fn(src, dst) is (dst in allowed), f"{fn.__name__}({src!r}, {dst!r})"
            assert fn(src, "nonexistent_state") is False


def test_cursor_pagination_roundtrip_and_invalid_rejection() -> None:
    from app.core.errors import AppError
    from app.core.pagination import decode_cursor, encode_cursor

    ts = datetime(2026, 12, 25, 10, 30, 0, tzinfo=UTC)
    item_id = uuid.uuid4()
    token = encode_cursor(ts, item_id)
    dec_ts, dec_id = decode_cursor(token)
    assert dec_ts == ts
    assert dec_id == item_id

    for bad in ("", "not-base64!!!", "e30", "a" * 300):
        with pytest.raises(AppError) as exc:
            decode_cursor(bad)
        assert exc.value.status_code == 422
        assert exc.value.code == "INVALID_CURSOR"


def test_upload_magic_byte_and_polyglot_scanner() -> None:
    from app.policies.upload_security import scan_uploaded_bytes

    valid_jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 32
    valid_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    valid_webp = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 16
    valid_pdf = b"%PDF-1.7\n" + b"\x00" * 32

    assert scan_uploaded_bytes(data=valid_jpeg, declared_content_type="image/jpeg").safe is True
    assert scan_uploaded_bytes(data=valid_png, declared_content_type="image/png").safe is True
    assert scan_uploaded_bytes(data=valid_webp, declared_content_type="image/webp").safe is True
    assert scan_uploaded_bytes(data=valid_pdf, declared_content_type="application/pdf").safe is True

    # MIME mismatch, empty, size mismatch, executables, polyglot SVG/HTML
    assert scan_uploaded_bytes(data=b"", declared_content_type="image/png").safe is False
    assert scan_uploaded_bytes(data=valid_png, declared_content_type="image/jpeg").safe is False
    assert (
        scan_uploaded_bytes(
            data=valid_png, declared_content_type="image/png", expected_size_bytes=999
        ).safe
        is False
    )
    assert (
        scan_uploaded_bytes(
            data=b"MZ\x90\x00" + b"\x00" * 32, declared_content_type="image/png"
        ).safe
        is False
    )
    assert (
        scan_uploaded_bytes(
            data=b"\x7fELF\x02\x01\x01" + b"\x00" * 32, declared_content_type="application/pdf"
        ).safe
        is False
    )
    assert (
        scan_uploaded_bytes(
            data=b"PK\x03\x04" + b"\x00" * 32, declared_content_type="image/jpeg"
        ).safe
        is False
    )
    assert (
        scan_uploaded_bytes(
            data=b"\x89PNG\r\n\x1a\n<script>alert(1)</script>",
            declared_content_type="image/png",
        ).safe
        is False
    )
    assert (
        scan_uploaded_bytes(
            data=b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
            declared_content_type="image/png",
        ).safe
        is False
    )


def test_account_deletion_request_schema_and_auth_guards() -> None:
    from app.schemas.auth import AccountDeletionRequest

    with pytest.raises(ValidationError):
        AccountDeletionRequest.model_validate({"reason": "leaving", "is_platform_admin": False})

    app = create_app()
    client = TestClient(app)

    # Requires CSRF & auth
    no_csrf = client.post("/api/v1/me/deletion-request", json={"reason": "bye"})
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_INVALID"

    client.cookies.set(CSRF_COOKIE_NAME, "csrf-del")
    no_auth = client.post(
        "/api/v1/me/deletion-request",
        json={"reason": "bye"},
        headers={"X-CSRF-Token": "csrf-del"},
    )
    assert no_auth.status_code == 401

