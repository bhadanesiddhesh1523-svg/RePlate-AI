import os
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.deps import require_admin, require_org_role
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_token,
    verify_csrf_tokens,
)
from app.db.session import get_db_session, normalize_async_url
from app.main import create_app
from app.models.identity import User
from app.services import auth_service

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL_DIRECT")


def test_jwt_access_token_roundtrip_and_expiry() -> None:
    uid = uuid.uuid4()
    token = create_access_token(user_id=uid)
    assert decode_access_token(token) == uid

    settings = get_settings()
    expired = jwt.encode(
        {
            "sub": str(uid),
            "type": "access",
            "iat": int((datetime.now(UTC) - timedelta(hours=1)).timestamp()),
            "exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()),
        },
        settings.JWT_SIGNING_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(expired)


def test_csrf_double_submit_comparison() -> None:
    assert verify_csrf_tokens("abc", "abc") is True
    assert verify_csrf_tokens("abc", "xyz") is False
    assert verify_csrf_tokens(None, "abc") is False
    assert verify_csrf_tokens("abc", None) is False


@pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL or DATABASE_URL_DIRECT not set; skipping DB auth/RBAC tests.",
)
def test_google_login_rotation_reuse_csrf_and_rbac(monkeypatch: pytest.MonkeyPatch) -> None:
    assert TEST_DB_URL is not None
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id")
    get_settings.cache_clear()

    async_engine = create_async_engine(
        normalize_async_url(TEST_DB_URL),
        poolclass=NullPool,
    )
    session_factory = async_sessionmaker(async_engine, expire_on_commit=False, class_=AsyncSession)

    app = create_app()

    # Temporary test routes to exercise DB-backed RBAC dependencies
    rbac_router = APIRouter(prefix="/api/v1/_test_rbac")

    @rbac_router.get("/admin")
    async def _admin_only(_admin: User = Depends(require_admin)) -> dict[str, str]:
        return {"ok": "admin"}

    @rbac_router.get("/ngo/{org_id}")
    async def _ngo_only(
        _member: object = Depends(require_org_role(org_type="ngo")),
    ) -> dict[str, str]:
        return {"ok": "ngo"}

    app.include_router(rbac_router)

    async def _override_db() -> Any:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_db

    sub = f"google-sub-{uuid.uuid4().hex}"
    email = f"auth-{uuid.uuid4().hex[:8]}@demo.local"

    def _fake_verify_ok(credential: str, client_id: str) -> dict[str, Any]:
        assert client_id == "test-google-client-id"
        if credential == "expired-token":
            raise ValueError("Token expired")
        if credential == "unverified-email":
            return {"sub": sub, "email": email, "email_verified": False}
        return {
            "sub": sub,
            "email": email,
            "email_verified": True,
            "name": "Demo Tester",
        }

    monkeypatch.setattr(auth_service, "verify_google_id_token", _fake_verify_ok)

    with TestClient(app) as client:
        # 1. Invalid/expired Google token rejected
        bad = client.post("/api/v1/auth/google", json={"credential": "expired-token"})
        assert bad.status_code == 401
        assert bad.json()["error"]["code"] == "INVALID_GOOGLE_CREDENTIAL"

        # 2. Unverified email rejected
        unverified = client.post("/api/v1/auth/google", json={"credential": "unverified-email"})
        assert unverified.status_code == 401
        assert unverified.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"

        # 3. Valid Google sign-in succeeds and sets HttpOnly cookies
        ok = client.post("/api/v1/auth/google", json={"credential": "valid-google-token"})
        assert ok.status_code == 200
        csrf1 = ok.json()["csrf_token"]
        refresh1 = client.cookies.get("rb_refresh")
        assert refresh1 is not None
        assert client.cookies.get("rb_access") is not None

        # Verify raw refresh token is NOT stored in DB (only SHA-256 hash)
        sync_engine = create_engine(normalize_async_url(TEST_DB_URL))
        with sync_engine.connect() as conn:
            row = conn.execute(
                text("SELECT token_hash FROM refresh_sessions WHERE token_hash = :h"),
                {"h": hash_token(refresh1)},
            ).first()
            assert row is not None
            raw_row = conn.execute(
                text("SELECT token_hash FROM refresh_sessions WHERE token_hash = :r"),
                {"r": refresh1},
            ).first()
            assert raw_row is None

        # 4. CSRF check blocks refresh without matching X-CSRF-Token
        no_csrf = client.post("/api/v1/auth/refresh")
        assert no_csrf.status_code == 403
        assert no_csrf.json()["error"]["code"] == "CSRF_INVALID"

        # 5. Valid refresh rotation issues new token
        rotated = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf1})
        assert rotated.status_code == 200
        csrf2 = rotated.json()["csrf_token"]
        refresh2 = client.cookies.get("rb_refresh")
        assert refresh2 is not None and refresh2 != refresh1

        # 6. Reusing old refresh1 triggers family revocation
        client.cookies.set("rb_refresh", refresh1)
        reused = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf2})
        assert reused.status_code == 401
        assert reused.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

        # Newer refresh2 in same family is now also revoked
        client.cookies.set("rb_refresh", refresh2)
        after_reuse = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf2})
        assert after_reuse.status_code == 401
        assert after_reuse.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

        # 7. Role bypass blocked (client-supplied headers/roles ignored; DB enforces)
        admin_resp = client.get(
            "/api/v1/_test_rbac/admin",
            headers={"X-Role": "admin"},
        )
        assert admin_resp.status_code == 403
        assert admin_resp.json()["error"]["code"] == "FORBIDDEN_ADMIN"

        # Unapproved NGO membership blocked
        user_id = uuid.UUID(ok.json()["user"]["id"])
        ngo_id = uuid.uuid4()
        with sync_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organizations (id, type, legal_name, display_name, "
                    "address_line, city, state, postal_code, verification_status) "
                    "VALUES (:oid, 'ngo', 'Draft NGO', 'Draft NGO', '1 Rd', "
                    "'Nashik', 'MH', '422001', 'submitted')"
                ),
                {"oid": ngo_id},
            )
            conn.execute(
                text(
                    "INSERT INTO organization_members "
                "(id, organization_id, user_id, membership_role, active) "
                    "VALUES (:mid, :oid, :uid, 'owner', true)"
                ),
                {"mid": uuid.uuid4(), "oid": ngo_id, "uid": user_id},
            )

        ngo_blocked = client.get(f"/api/v1/_test_rbac/ngo/{ngo_id}")
        assert ngo_blocked.status_code == 403
        assert ngo_blocked.json()["error"]["code"] == "ORG_NOT_APPROVED"
        sync_engine.dispose()

    get_settings.cache_clear()
