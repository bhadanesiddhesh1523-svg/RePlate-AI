import os
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.security import create_access_token
from app.db.session import get_db_session, normalize_async_url
from app.main import create_app
from app.policies.verification import (
    can_transition_org_status,
    can_transition_volunteer_status,
    validate_verification_document,
)

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL_DIRECT")


def test_org_and_volunteer_transition_policies() -> None:
    assert can_transition_org_status("draft", "submitted") is True
    assert can_transition_org_status("draft", "approved") is False
    assert can_transition_org_status("submitted", "approved") is True
    assert can_transition_org_status("submitted", "rejected") is True
    assert can_transition_org_status("approved", "suspended") is True
    assert can_transition_org_status("rejected", "submitted") is True

    assert can_transition_volunteer_status("pending", "approved") is True
    assert can_transition_volunteer_status("pending", "suspended") is False
    assert can_transition_volunteer_status("approved", "suspended") is True

    assert validate_verification_document("application/pdf", 1024)[0] is True
    assert validate_verification_document("application/x-msdownload", 1024)[0] is False
    assert validate_verification_document("image/png", 0)[0] is False


@pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL or DATABASE_URL_DIRECT not set; skipping onboarding/admin DB tests.",
)
def test_onboarding_verification_and_admin_audit() -> None:
    assert TEST_DB_URL is not None
    async_engine = create_async_engine(normalize_async_url(TEST_DB_URL), poolclass=NullPool)
    session_factory = async_sessionmaker(async_engine, expire_on_commit=False, class_=AsyncSession)
    app = create_app()

    async def _override_db() -> Any:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_db

    owner_id = uuid.uuid4()
    outsider_id = uuid.uuid4()
    admin_id = uuid.uuid4()
    sync_engine = create_engine(normalize_async_url(TEST_DB_URL))
    with sync_engine.begin() as conn:
        for uid, email, is_admin in (
            (owner_id, f"owner-{owner_id.hex[:6]}@demo.local", False),
            (outsider_id, f"outsider-{outsider_id.hex[:6]}@demo.local", False),
            (admin_id, f"admin-{admin_id.hex[:6]}@demo.local", True),
        ):
            conn.execute(
                text(
                    "INSERT INTO users (id, email, display_name, is_platform_admin) "
                    "VALUES (:id, :email, 'Test User', :adm)"
                ),
                {"id": uid, "email": email, "adm": is_admin},
            )

    with TestClient(app) as client:
        csrf = "csrf-test-token"
        client.cookies.set("rb_csrf", csrf)
        client.cookies.set("rb_access", create_access_token(user_id=owner_id))

        created = client.post(
            "/api/v1/organizations",
            headers={"X-CSRF-Token": csrf},
            json={
                "type": "ngo",
                "legal_name": "Demo Shelter Trust",
                "display_name": "Demo Shelter Trust",
                "address_line": "10 College Road",
                "city": "Nashik",
                "state": "Maharashtra",
                "postal_code": "422005",
            },
        )
        assert created.status_code == 201
        org_id = created.json()["id"]
        assert created.json()["verification_status"] == "draft"

        # Register doc and submit
        doc = client.post(
            f"/api/v1/organizations/{org_id}/verification-documents",
            headers={"X-CSRF-Token": csrf},
            json={
                "document_type": "trust_registration",
                "content_type": "application/pdf",
                "size_bytes": 2048,
            },
        )
        assert doc.status_code == 201

        submitted = client.post(
            f"/api/v1/organizations/{org_id}/submit-verification",
            headers={"X-CSRF-Token": csrf},
        )
        assert submitted.status_code == 200
        assert submitted.json()["verification_status"] == "submitted"

        # Non-admin cannot approve or view admin queue
        assert client.get("/api/v1/admin/review-queue").status_code == 403
        assert (
            client.post(
                f"/api/v1/admin/organizations/{org_id}/approve",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 403
        )

        # Outsider cannot view private org record (IDOR blocked)
        client.cookies.set("rb_access", create_access_token(user_id=outsider_id))
        assert client.get(f"/api/v1/organizations/{org_id}").status_code == 403

        # Admin approves and audit log is recorded
        client.cookies.set("rb_access", create_access_token(user_id=admin_id))
        approved = client.post(
            f"/api/v1/admin/organizations/{org_id}/approve",
            headers={"X-CSRF-Token": csrf},
            json={"note": "Documents verified"},
        )
        assert approved.status_code == 200
        assert approved.json()["verification_status"] == "approved"

        audits = client.get("/api/v1/admin/audit-logs")
        assert audits.status_code == 200
        actions = [a["action"] for a in audits.json() if a["entity_id"] == org_id]
        assert "verification_approved" in actions

    sync_engine.dispose()
