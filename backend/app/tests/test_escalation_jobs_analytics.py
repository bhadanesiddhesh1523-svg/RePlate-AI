import os
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.security import create_access_token
from app.db.session import get_db_session, normalize_async_url
from app.jobs.runner import _advisory_lock_id
from app.main import create_app
from app.policies.escalation import (
    DEFAULT_ESCALATION_POLICY,
    MIN_FORECAST_HISTORY_DAYS,
    check_quantity_invariant,
    evaluate_demand_forecast,
    is_listing_reopenable,
    merge_escalation_policy,
)

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL_DIRECT")


def test_escalation_invariants_and_demand_forecast_policies() -> None:
    assert is_listing_reopenable("closed") is False
    assert is_listing_reopenable("cancelled") is False
    assert is_listing_reopenable("expired") is False
    assert is_listing_reopenable("published") is True
    assert is_listing_reopenable("incident_review") is True

    merged = merge_escalation_policy({"stalled_request_minutes": 10, "max_alternate_ngos": 9999})
    assert merged["stalled_request_minutes"] == 10
    assert merged["max_alternate_ngos"] == DEFAULT_ESCALATION_POLICY["max_alternate_ngos"]

    assert check_quantity_invariant(
        quantity_total=Decimal("50"),
        quantity_available=Decimal("20"),
        active_allocated_sum=Decimal("30"),
    ) is True
    assert check_quantity_invariant(
        quantity_total=Decimal("50"),
        quantity_available=Decimal("25"),
        active_allocated_sum=Decimal("30"),
    ) is False

    # Insufficient history -> refuses numeric forecast
    few_days = evaluate_demand_forecast([10.0, 12.0, 11.0])
    assert few_days.status == "insufficient_data"
    assert few_days.coverage_days == 3
    assert few_days.required_days == MIN_FORECAST_HISTORY_DAYS
    assert few_days.predicted_next_day_qty is None
    assert "MAE" in few_days.evaluation_plan

    # >= 14 clean daily observations -> baseline forecast with MAE & RMSE
    history = [20.0 + (i % 5) for i in range(18)]
    baseline = evaluate_demand_forecast(history)
    assert baseline.status == "baseline_available"
    assert baseline.predicted_next_day_qty is not None
    assert baseline.mae is not None and baseline.rmse is not None

    # Advisory lock ID is deterministic 32-bit signed int
    lid = _advisory_lock_id("escalate_stalled")
    assert lid == _advisory_lock_id("escalate_stalled")
    assert -(2**31) <= lid < 2**31


def test_internal_jobs_excluded_from_openapi_and_secret_required() -> None:
    app = create_app()
    schema = app.openapi()
    paths = schema.get("paths", {})
    assert not any(path.startswith("/api/v1/internal/jobs") for path in paths)

    with TestClient(app) as client:
        no_secret = client.post("/api/v1/internal/jobs/expire_listings")
        assert no_secret.status_code == 403
        bad_secret = client.post(
            "/api/v1/internal/jobs/expire_listings",
            headers={"X-Cron-Secret": "wrong-secret"},
        )
        assert bad_secret.status_code == 403


@pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL or DATABASE_URL_DIRECT not set; skipping Phase 9 DB tests.",
)
def test_phase9_jobs_idempotency_dedupe_closed_listings_and_analytics() -> None:
    assert TEST_DB_URL is not None
    sync_engine = create_engine(normalize_async_url(TEST_DB_URL))
    async_engine = create_async_engine(normalize_async_url(TEST_DB_URL), poolclass=NullPool)
    session_factory = async_sessionmaker(async_engine, expire_on_commit=False, class_=AsyncSession)
    app = create_app()

    async def _override_db() -> Any:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_db

    donor_uid = uuid.uuid4()
    ngo1_uid = uuid.uuid4()
    ngo2_uid = uuid.uuid4()
    admin_uid = uuid.uuid4()
    donor_oid = uuid.uuid4()
    ngo1_oid = uuid.uuid4()
    ngo2_oid = uuid.uuid4()
    urgent_listing_id = uuid.uuid4()
    closed_listing_id = uuid.uuid4()
    stalled_req_id = uuid.uuid4()
    confirmed_alloc_id = uuid.uuid4()
    collected_alloc_id = uuid.uuid4()
    now = datetime.now(UTC)

    with sync_engine.begin() as conn:
        for uid, email, is_adm in (
            (donor_uid, f"p9d-{donor_uid.hex[:6]}@demo.local", False),
            (ngo1_uid, f"p9n1-{ngo1_uid.hex[:6]}@demo.local", False),
            (ngo2_uid, f"p9n2-{ngo2_uid.hex[:6]}@demo.local", False),
            (admin_uid, f"p9a-{admin_uid.hex[:6]}@demo.local", True),
        ):
            conn.execute(
                text(
                    "INSERT INTO users (id, email, display_name, is_platform_admin) "
                    "VALUES (:id, :em, 'Phase 9 User', :adm)"
                ),
                {"id": uid, "em": email, "adm": is_adm},
            )
        conn.execute(
            text(
                "INSERT INTO organizations (id, type, donor_kind, legal_name, display_name, "
                "address_line, city, state, postal_code, lat, lon, public_lat, public_lon, "
                "verification_status) VALUES (:id, 'donor', 'restaurant', 'P9 Donor', 'P9 Donor', "
                "'1 Road', 'Nashik', 'MH', '422001', 20.0059, 73.7686, 20.01, 73.77, 'approved')"
            ),
            {"id": donor_oid},
        )
        for oid, name in ((ngo1_oid, "P9 NGO 1"), (ngo2_oid, "P9 NGO 2")):
            conn.execute(
                text(
                    "INSERT INTO organizations (id, type, legal_name, display_name, "
                    "address_line, city, state, postal_code, lat, lon, public_lat, public_lon, "
                    "verification_status) VALUES (:id, 'ngo', :nm, :nm, '2 Road', 'Nashik', 'MH', "
                    "'422002', 19.9975, 73.7898, 20.00, 73.79, 'approved')"
                ),
                {"id": oid, "nm": name},
            )
        for oid, uid in ((donor_oid, donor_uid), (ngo1_oid, ngo1_uid), (ngo2_oid, ngo2_uid)):
            conn.execute(
                text(
                    "INSERT INTO organization_members (id, organization_id, user_id, "
                    "membership_role, active) VALUES (:mid, :oid, :uid, 'owner', true)"
                ),
                {"mid": uuid.uuid4(), "oid": oid, "uid": uid},
            )

        # Urgent published listing with remaining qty and stalled pending request
        conn.execute(
            text(
                "INSERT INTO food_listings (id, ticket_code, donor_org_id, created_by, title, "
                "category, diet_type, quantity_total, quantity_available, unit, prepared_at, "
                "declared_last_consumption_at, pickup_start_at, pickup_end_at, lifecycle_status) "
                "VALUES (:lid, :code, :doid, :uid, 'Urgent Dal', 'cooked_meal', 'Veg', 40, 25, "
                "'kg', :prep, :cons, :ps, :pe, 'published')"
            ),
            {
                "lid": urgent_listing_id,
                "code": f"RB-{uuid.uuid4().hex[:6].upper()}",
                "doid": donor_oid,
                "uid": donor_uid,
                "prep": now - timedelta(hours=1),
                "cons": now + timedelta(hours=3),
                "ps": now - timedelta(minutes=30),
                "pe": now + timedelta(minutes=30),
            },
        )
        conn.execute(
            text(
                "INSERT INTO food_safety_records (id, listing_id, food_source, preparation_at, "
                "last_consumption_at, allergens, allergens_known, storage_condition, "
                "handling_declaration, is_packaged, declaration_accepted_at, declared_by) "
                "VALUES (:id, :lid, 'Kitchen', :prep, :cons, '{}', true, 'Hot', true, false, "
                ":now, :uid)"
            ),
            {
                "id": uuid.uuid4(),
                "lid": urgent_listing_id,
                "prep": now - timedelta(hours=1),
                "cons": now + timedelta(hours=3),
                "now": now,
                "uid": donor_uid,
            },
        )
        # Stalled request from NGO 1 (created 40 min ago) -> NGO 2 remains alternate NGO!
        conn.execute(
            text(
                "INSERT INTO donation_requests (id, listing_id, ngo_org_id, requested_by, "
                "requested_quantity, status, created_at) VALUES (:rid, :lid, :ngo, :uid, 10, "
                "'pending', :old)"
            ),
            {
                "rid": stalled_req_id,
                "lid": urgent_listing_id,
                "ngo": ngo1_oid,
                "uid": ngo1_uid,
                "old": now - timedelta(minutes=40),
            },
        )
        # Confirmed allocation (15 kg) to NGO 1 -> reminder target
        req2_id = uuid.uuid4()
        conn.execute(
            text(
                "INSERT INTO donation_requests (id, listing_id, ngo_org_id, requested_by, "
                "requested_quantity, status) VALUES (:rid, :lid, :ngo, :uid, 15, 'accepted')"
            ),
            {"rid": req2_id, "lid": urgent_listing_id, "ngo": ngo1_oid, "uid": ngo1_uid},
        )
        conn.execute(
            text(
                "INSERT INTO allocations (id, listing_id, ngo_org_id, request_id, quantity, "
                "status, reservation_expires_at, confirmed_at) "
                "VALUES (:aid, :lid, :ngo, :rid, 15, 'confirmed', :exp, :now)"
            ),
            {
                "aid": confirmed_alloc_id,
                "lid": urgent_listing_id,
                "ngo": ngo1_oid,
                "rid": req2_id,
                "exp": now + timedelta(minutes=25),
                "now": now,
            },
        )

        # Already-closed listing -> must NEVER reopen!
        conn.execute(
            text(
                "INSERT INTO food_listings (id, ticket_code, donor_org_id, created_by, title, "
                "category, diet_type, quantity_total, quantity_available, unit, prepared_at, "
                "declared_last_consumption_at, pickup_start_at, pickup_end_at, lifecycle_status, "
                "closed_at) VALUES (:lid, :code, :doid, :uid, 'Closed Rice', 'cooked_meal', "
                "'Veg', 20, 0, 'kg', :prep, :cons, :ps, :pe, 'closed', :now)"
            ),
            {
                "lid": closed_listing_id,
                "code": f"RB-{uuid.uuid4().hex[:6].upper()}",
                "doid": donor_oid,
                "uid": donor_uid,
                "prep": now - timedelta(hours=3),
                "cons": now + timedelta(hours=1),
                "ps": now - timedelta(hours=2),
                "pe": now - timedelta(minutes=10),
                "now": now,
            },
        )
        req3_id = uuid.uuid4()
        conn.execute(
            text(
                "INSERT INTO donation_requests (id, listing_id, ngo_org_id, requested_by, "
                "requested_quantity, status) VALUES (:rid, :lid, :ngo, :uid, 20, 'accepted')"
            ),
            {"rid": req3_id, "lid": closed_listing_id, "ngo": ngo1_oid, "uid": ngo1_uid},
        )
        conn.execute(
            text(
                "INSERT INTO allocations (id, listing_id, ngo_org_id, request_id, quantity, "
                "status, reservation_expires_at, confirmed_at, collected_at) "
                "VALUES (:aid, :lid, :ngo, :rid, 20, 'collected', :exp, :now, :now)"
            ),
            {
                "aid": collected_alloc_id,
                "lid": closed_listing_id,
                "ngo": ngo1_oid,
                "rid": req3_id,
                "exp": now - timedelta(minutes=20),
                "now": now,
            },
        )

    settings = get_settings()
    csrf = "csrf-p9"
    with TestClient(app) as client:
        client.cookies.set("rb_csrf", csrf)
        cron_headers = {"X-Cron-Secret": settings.CRON_SECRET}

        # 1. Run escalate_stalled twice -> dedupe prevents repeated notifications
        esc1 = client.post("/api/v1/internal/jobs/escalate_stalled", headers=cron_headers)
        assert esc1.status_code == 200
        assert esc1.json()["status"] == "succeeded"
        assert esc1.json()["processed_count"] >= 2

        esc2 = client.post("/api/v1/internal/jobs/escalate_stalled", headers=cron_headers)
        assert esc2.status_code == 200
        assert esc2.json()["processed_count"] == 0

        # Alternate NGO 2 received notification once; donor received escalation once
        client.cookies.set("rb_access", create_access_token(user_id=ngo2_uid))
        inbox2 = client.get("/api/v1/notifications")
        assert inbox2.status_code == 200
        assert any(i["type"] == "alternate_ngo_opportunity" for i in inbox2.json()["items"])

        # 2. Run send_reminders twice -> dedupe prevents spam
        rem1 = client.post("/api/v1/internal/jobs/send_reminders", headers=cron_headers)
        assert rem1.status_code == 200
        assert rem1.json()["processed_count"] >= 1
        rem2 = client.post("/api/v1/internal/jobs/send_reminders", headers=cron_headers)
        assert rem2.status_code == 200
        assert rem2.json()["processed_count"] == 0

        # 3. Advisory lock contention causes concurrent job invocation to skip cleanly
        lock_id = _advisory_lock_id("expire_listings")
        with sync_engine.connect() as lock_conn:
            acquired = bool(
                lock_conn.execute(
                    text("SELECT pg_try_advisory_lock(:lid)"), {"lid": lock_id}
                ).scalar_one()
            )
            assert acquired is True
            skipped = client.post("/api/v1/internal/jobs/expire_listings", headers=cron_headers)
            assert skipped.status_code == 200
            assert skipped.json()["status"] == "skipped"
            assert skipped.json()["lock_acquired"] is False
            lock_conn.execute(text("SELECT pg_advisory_unlock(:lid)"), {"lid": lock_id})

        # 4. Closed listing never reopens (even if an incident tries to resume it)
        client.cookies.set("rb_access", create_access_token(user_id=donor_uid))
        inc_closed = client.post(
            "/api/v1/incidents",
            headers={"X-CSRF-Token": csrf},
            json={
                "listing_id": str(closed_listing_id),
                "category": "other",
                "description": "Post-closure quality note",
            },
        )
        assert inc_closed.status_code == 201
        inc_id = inc_closed.json()["id"]

        client.cookies.set("rb_access", create_access_token(user_id=admin_uid))
        reopen_attempt = client.patch(
            f"/api/v1/admin/incidents/{inc_id}",
            headers={"X-CSRF-Token": csrf},
            json={
                "status": "resolved",
                "resolution_note": "Attempt reopen",
                "listing_action": "resume_published",
            },
        )
        assert reopen_attempt.status_code == 409
        assert reopen_attempt.json()["error"]["code"] == "LISTING_TERMINAL"

        with sync_engine.connect() as conn:
            closed_st = str(
                conn.execute(
                    text("SELECT lifecycle_status FROM food_listings WHERE id = :lid"),
                    {"lid": closed_listing_id},
                ).scalar_one()
            )
            assert closed_st == "closed"

        # 5. Verified analytics keep quantities separate & forecast shows insufficient_data
        impact_before = client.get("/api/v1/analytics/impact")
        assert impact_before.status_code == 200
        ib = impact_before.json()
        assert Decimal(str(ib["posted_quantity"])) >= Decimal("60")
        assert Decimal(str(ib["allocated_quantity"])) >= Decimal("35")
        assert Decimal(str(ib["collected_quantity"])) >= Decimal("20")
        assert Decimal(str(ib["distributed_quantity"])) == Decimal("0")
        assert ib["has_recipient_confirmation"] is False
        assert ib["forecast"]["status"] == "insufficient_data"

        # Mark collected allocation distributed -> distributed_quantity updates separately
        client.cookies.set("rb_access", create_access_token(user_id=ngo1_uid))
        dist = client.post(
            f"/api/v1/allocations/{collected_alloc_id}/distribute",
            headers={"X-CSRF-Token": csrf},
        )
        assert dist.status_code == 200

        client.cookies.set("rb_access", create_access_token(user_id=admin_uid))
        impact_after = client.get("/api/v1/analytics/impact")
        assert impact_after.status_code == 200
        ia = impact_after.json()
        assert ia["has_recipient_confirmation"] is True
        assert Decimal(str(ia["distributed_quantity"])) >= Decimal("20")

        # 6. check_invariants & purge_expired_tokens jobs succeed
        inv = client.post("/api/v1/internal/jobs/check_invariants", headers=cron_headers)
        assert inv.status_code == 200
        assert inv.json()["status"] == "succeeded"

        purge = client.post("/api/v1/internal/jobs/purge_expired_tokens", headers=cron_headers)
        assert purge.status_code == 200
        assert purge.json()["status"] == "succeeded"

    sync_engine.dispose()
