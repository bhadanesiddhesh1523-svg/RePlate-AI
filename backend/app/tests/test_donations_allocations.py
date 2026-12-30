import asyncio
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

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import create_access_token
from app.db.session import get_db_session, normalize_async_url
from app.jobs.expiration import expire_reservations_and_listings
from app.main import create_app
from app.models.identity import User
from app.policies.allocation import (
    ALLOWED_ALLOCATION_TRANSITIONS,
    ALLOWED_REQUEST_TRANSITIONS,
    can_transition_allocation,
    can_transition_request,
    compute_grant_quantity,
)
from app.policies.listings import (
    ALLOWED_LISTING_TRANSITIONS,
    can_transition_listing_status,
    compute_fulfilment_status,
    compute_urgency_level,
    is_diet_compatible,
    is_listing_requestable,
    validate_food_image,
    validate_listing_deadlines,
)
from app.services.allocation_service import AllocationService
from app.services.storage_service import generate_presigned_put

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL_DIRECT")


def test_listing_deadlines_and_transit_buffer() -> None:
    now = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
    ok, err = validate_listing_deadlines(
        now=now,
        prepared_at=now - timedelta(minutes=30),
        pickup_start_at=now,
        pickup_end_at=now + timedelta(hours=2),
        declared_last_consumption_at=now + timedelta(hours=2, minutes=30),
        transit_buffer_minutes=30,
    )
    assert ok is True
    assert err is None

    # Violates 30-minute transit buffer
    ok_buf, err_buf = validate_listing_deadlines(
        now=now,
        prepared_at=now - timedelta(minutes=30),
        pickup_start_at=now,
        pickup_end_at=now + timedelta(hours=2),
        declared_last_consumption_at=now + timedelta(hours=2, minutes=15),
        transit_buffer_minutes=30,
    )
    assert ok_buf is False
    assert err_buf is not None and "30 minutes" in err_buf

    # Past pickup window rejected
    ok_past, _ = validate_listing_deadlines(
        now=now,
        prepared_at=now - timedelta(hours=2),
        pickup_start_at=now - timedelta(hours=2),
        pickup_end_at=now - timedelta(minutes=1),
        declared_last_consumption_at=now + timedelta(hours=2),
        transit_buffer_minutes=30,
    )
    assert ok_past is False

    # Naive datetimes normalized safely without raising TypeError
    ok_naive, _ = validate_listing_deadlines(
        now=now,
        prepared_at=datetime(2026, 12, 24, 9, 30),
        pickup_start_at=datetime(2026, 12, 24, 10, 0),
        pickup_end_at=datetime(2026, 12, 24, 12, 0),
        declared_last_consumption_at=datetime(2026, 12, 24, 13, 0),
        transit_buffer_minutes=30,
    )
    assert ok_naive is True


def test_fulfilment_urgency_diet_and_requestability_policies() -> None:
    now = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
    assert compute_fulfilment_status(
        quantity_total=Decimal("50"), quantity_available=Decimal("50")
    ) == "unallocated"
    assert compute_fulfilment_status(
        quantity_total=Decimal("50"), quantity_available=Decimal("20")
    ) == "partially_allocated"
    assert compute_fulfilment_status(
        quantity_total=Decimal("50"), quantity_available=Decimal("0")
    ) == "fully_allocated"

    assert (
        compute_urgency_level(
            now=now,
            pickup_start_at=now - timedelta(hours=1),
            pickup_end_at=now + timedelta(hours=3),
            lifecycle_status="published",
        )
        == "open"
    )
    assert (
        compute_urgency_level(
            now=now,
            pickup_start_at=now - timedelta(hours=2),
            pickup_end_at=now + timedelta(minutes=60),
            lifecycle_status="published",
        )
        == "tight"
    )
    assert (
        compute_urgency_level(
            now=now,
            pickup_start_at=now - timedelta(hours=3),
            pickup_end_at=now + timedelta(minutes=20),
            lifecycle_status="published",
        )
        == "critical"
    )
    assert (
        compute_urgency_level(
            now=now,
            pickup_start_at=now - timedelta(hours=3),
            pickup_end_at=now - timedelta(minutes=1),
            lifecycle_status="published",
        )
        == "closed"
    )

    assert is_listing_requestable(
        lifecycle_status="published",
        pickup_end_at=now + timedelta(minutes=15),
        quantity_available=Decimal("10"),
        now=now,
    ) is True
    assert is_listing_requestable(
        lifecycle_status="expired",
        pickup_end_at=now + timedelta(minutes=15),
        quantity_available=Decimal("10"),
        now=now,
    ) is False
    assert is_listing_requestable(
        lifecycle_status="published",
        pickup_end_at=now - timedelta(seconds=1),
        quantity_available=Decimal("10"),
        now=now,
    ) is False
    assert is_listing_requestable(
        lifecycle_status="published",
        pickup_end_at=now + timedelta(minutes=15),
        quantity_available=Decimal("0"),
        now=now,
    ) is False

    assert is_diet_compatible("Veg", []) is True
    assert is_diet_compatible("Veg", ["veg", "vegan"]) is True
    assert is_diet_compatible("Non-Veg", ["veg"]) is False


def test_state_machines_grant_and_storage_signing() -> None:
    all_listing = set(ALLOWED_LISTING_TRANSITIONS.keys())
    for src, targets in ALLOWED_LISTING_TRANSITIONS.items():
        for dst in all_listing:
            assert can_transition_listing_status(src, dst) is (dst in targets)

    all_req = set(ALLOWED_REQUEST_TRANSITIONS.keys())
    for src, targets in ALLOWED_REQUEST_TRANSITIONS.items():
        for dst in all_req:
            assert can_transition_request(src, dst) is (dst in targets)

    all_alloc = set(ALLOWED_ALLOCATION_TRANSITIONS.keys())
    for src, targets in ALLOWED_ALLOCATION_TRANSITIONS.items():
        for dst in all_alloc:
            assert can_transition_allocation(src, dst) is (dst in targets)

    assert compute_grant_quantity(
        requested_quantity=Decimal("15"),
        quantity_available=Decimal("10"),
    ) == Decimal("10")
    assert compute_grant_quantity(
        requested_quantity=Decimal("15"),
        quantity_available=Decimal("20"),
        override_quantity=Decimal("8"),
    ) == Decimal("8")

    assert validate_food_image("image/jpeg", 1024)[0] is True
    assert validate_food_image("application/pdf", 1024)[0] is False
    assert validate_food_image("image/png", 6 * 1024 * 1024)[0] is False

    unconfigured = generate_presigned_put(
        settings=Settings(),
        storage_key="food-images/1/a.jpg",
        content_type="image/jpeg",
    )
    assert unconfigured.storage_configured is False
    assert unconfigured.upload_url is None

    configured = generate_presigned_put(
        settings=Settings(
            OBJECT_STORAGE_PROVIDER="r2",
            OBJECT_STORAGE_CREDENTIALS="testaccess:testsecret",
            OBJECT_STORAGE_ENDPOINT="https://account.r2.cloudflarestorage.com",
            OBJECT_STORAGE_BUCKET="rescuebite-dev",
            OBJECT_STORAGE_REGION="auto",
        ),
        storage_key="food-images/1/a.jpg",
        content_type="image/jpeg",
        now=datetime(2026, 12, 24, 10, 0, tzinfo=UTC),
    )
    assert configured.storage_configured is True
    assert configured.upload_method == "PUT"
    assert configured.upload_url is not None
    assert "X-Amz-Signature=" in configured.upload_url
    assert configured.upload_headers == {"Content-Type": "image/jpeg"}


def _setup_sync_and_async_db() -> tuple[Any, Any]:
    assert TEST_DB_URL is not None
    sync_engine = create_engine(normalize_async_url(TEST_DB_URL))
    async_engine = create_async_engine(normalize_async_url(TEST_DB_URL), poolclass=NullPool)
    session_factory = async_sessionmaker(async_engine, expire_on_commit=False, class_=AsyncSession)
    return sync_engine, session_factory


def _insert_user(conn: Any, user_id: uuid.UUID, email: str, is_admin: bool = False) -> None:
    conn.execute(
        text(
            "INSERT INTO users (id, email, display_name, is_platform_admin) "
            "VALUES (:id, :email, 'Phase 6 User', :adm)"
        ),
        {"id": user_id, "email": email, "adm": is_admin},
    )


def _insert_org(
    conn: Any,
    org_id: uuid.UUID,
    *,
    org_type: str,
    user_id: uuid.UUID,
    status: str = "approved",
    address: str = "101 MG Road",
) -> None:
    conn.execute(
        text(
            "INSERT INTO organizations (id, type, donor_kind, legal_name, display_name, "
            "address_line, city, state, postal_code, contact_phone, verification_status) "
            "VALUES (:id, :tp, :dk, :name, :name, :addr, 'Nashik', 'Maharashtra', "
            "'422001', '+919999999999', :st)"
        ),
        {
            "id": org_id,
            "tp": org_type,
            "dk": "restaurant" if org_type == "donor" else None,
            "name": f"{org_type.upper()}-{org_id.hex[:6]}",
            "addr": address,
            "st": status,
        },
    )
    conn.execute(
        text(
            "INSERT INTO organization_members "
            "(id, organization_id, user_id, membership_role, active) "
            "VALUES (:mid, :oid, :uid, 'owner', true)"
        ),
        {"mid": uuid.uuid4(), "oid": org_id, "uid": user_id},
    )


@pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL or DATABASE_URL_DIRECT not set; skipping Phase 6 DB tests.",
)
def test_phase6_donor_to_ngo_lifecycle_and_authorization() -> None:
    sync_engine, session_factory = _setup_sync_and_async_db()
    app = create_app()

    async def _override_db() -> Any:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_db

    donor_user_id = uuid.uuid4()
    ngo_user_id = uuid.uuid4()
    unverified_ngo_user_id = uuid.uuid4()
    donor_org_id = uuid.uuid4()
    ngo_org_id = uuid.uuid4()
    unverified_ngo_id = uuid.uuid4()

    with sync_engine.begin() as conn:
        _insert_user(conn, donor_user_id, f"donor-{donor_user_id.hex[:6]}@demo.local")
        _insert_user(conn, ngo_user_id, f"ngo-{ngo_user_id.hex[:6]}@demo.local")
        _insert_user(
            conn, unverified_ngo_user_id, f"ung-{unverified_ngo_user_id.hex[:6]}@demo.local"
        )
        _insert_org(
            conn, donor_org_id, org_type="donor", user_id=donor_user_id, status="approved"
        )
        _insert_org(conn, ngo_org_id, org_type="ngo", user_id=ngo_user_id, status="approved")
        _insert_org(
            conn,
            unverified_ngo_id,
            org_type="ngo",
            user_id=unverified_ngo_user_id,
            status="submitted",
        )

    now = datetime.now(UTC)
    csrf = "csrf-phase6"

    with TestClient(app) as client:
        client.cookies.set("rb_csrf", csrf)
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))

        # 1. Create draft without handling declaration accepted yet
        draft = client.post(
            "/api/v1/donations",
            headers={"X-CSRF-Token": csrf},
            json={
                "donor_org_id": str(donor_org_id),
                "title": "Steamed Rice & Dal",
                "category": "cooked_meal",
                "diet_type": "Veg",
                "quantity_total": 40,
                "unit": "kg",
                "prepared_at": (now - timedelta(minutes=20)).isoformat(),
                "pickup_start_at": now.isoformat(),
                "pickup_end_at": (now + timedelta(hours=2)).isoformat(),
                "declared_last_consumption_at": (now + timedelta(hours=3)).isoformat(),
                "safety": {
                    "food_source": "Main Kitchen",
                    "allergens": ["dairy"],
                    "allergens_known": True,
                    "storage_condition": "Hot-held above 60C",
                    "handling_declaration": False,
                    "is_packaged": False,
                },
            },
        )
        assert draft.status_code == 201
        listing_id = draft.json()["id"]
        assert draft.json()["lifecycle_status"] == "draft"
        assert draft.json()["fulfilment_status"] == "unallocated"

        # Publish must fail without handling declaration
        no_decl = client.post(
            f"/api/v1/donations/{listing_id}/publish",
            headers={"X-CSRF-Token": csrf},
        )
        assert no_decl.status_code == 422
        assert no_decl.json()["error"]["code"] == "DECLARATION_REQUIRED"

        # NGO cannot view donor's draft
        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        assert client.get(f"/api/v1/donations/{listing_id}").status_code == 403

        # Donor edits draft to accept declaration and registers image
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        edited = client.patch(
            f"/api/v1/donations/{listing_id}",
            headers={"X-CSRF-Token": csrf},
            json={
                "quantity_total": 50,
                "safety": {
                    "food_source": "Main Kitchen",
                    "allergens": ["dairy"],
                    "allergens_known": True,
                    "storage_condition": "Hot-held above 60C",
                    "handling_declaration": True,
                    "is_packaged": False,
                },
            },
        )
        assert edited.status_code == 200
        assert Decimal(str(edited.json()["quantity_total"])) == Decimal("50")

        img = client.post(
            f"/api/v1/donations/{listing_id}/images",
            headers={"X-CSRF-Token": csrf},
            json={"content_type": "image/jpeg", "size_bytes": 120000},
        )
        assert img.status_code == 201
        assert img.json()["storage_key"].startswith(f"food-images/{listing_id}/")

        published = client.post(
            f"/api/v1/donations/{listing_id}/publish",
            headers={"X-CSRF-Token": csrf},
        )
        assert published.status_code == 200
        assert published.json()["lifecycle_status"] == "published"
        assert published.json()["is_requestable"] is True

        # Locked fields cannot change after publish
        locked = client.patch(
            f"/api/v1/donations/{listing_id}",
            headers={"X-CSRF-Token": csrf},
            json={"quantity_total": 80},
        )
        assert locked.status_code == 409
        assert locked.json()["error"]["code"] == "LISTING_FIELD_LOCKED_AFTER_PUBLISH"

        # 2. Unverified NGO blocked from browsing & requesting
        client.cookies.set("rb_access", create_access_token(user_id=unverified_ngo_user_id))
        assert client.get("/api/v1/donations").status_code == 403
        unverified_req = client.post(
            f"/api/v1/donations/{listing_id}/requests",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "unv-req-1"},
            json={"ngo_org_id": str(unverified_ngo_id), "requested_quantity": 10},
        )
        assert unverified_req.status_code == 403
        assert unverified_req.json()["error"]["code"] == "ORG_NOT_APPROVED"

        # 3. Approved NGO browses, sees coarse area only, and requests
        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        browsed = client.get(
            "/api/v1/donations?status=published&diet_type=Veg&requestable_only=true"
        )
        assert browsed.status_code == 200
        ids = [item["id"] for item in browsed.json()]
        assert listing_id in ids
        detail_pre = client.get(f"/api/v1/donations/{listing_id}")
        assert detail_pre.status_code == 200
        assert detail_pre.json()["exact_address"] is None

        req_resp = client.post(
            f"/api/v1/donations/{listing_id}/requests",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "ngo-req-1"},
            json={"ngo_org_id": str(ngo_org_id), "requested_quantity": 30},
        )
        assert req_resp.status_code == 201
        request_id = req_resp.json()["id"]

        # Replay Idempotency-Key returns same request; conflict returns 409
        replay_req = client.post(
            f"/api/v1/donations/{listing_id}/requests",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "ngo-req-1"},
            json={"ngo_org_id": str(ngo_org_id), "requested_quantity": 30},
        )
        assert replay_req.status_code == 201
        assert replay_req.json()["id"] == request_id

        conflict_req = client.post(
            f"/api/v1/donations/{listing_id}/requests",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "ngo-req-1"},
            json={"ngo_org_id": str(ngo_org_id), "requested_quantity": 25},
        )
        assert conflict_req.status_code == 409

        # NGO cannot accept its own request
        ngo_accept = client.post(
            f"/api/v1/requests/{request_id}/accept",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "ngo-acc-1"},
            json={"allocated_quantity": 20},
        )
        assert ngo_accept.status_code == 403

        # 4. Donor accepts partial quantity (20 of 30)
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        alloc_resp = client.post(
            f"/api/v1/requests/{request_id}/accept",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "donor-acc-1"},
            json={"allocated_quantity": 20},
        )
        assert alloc_resp.status_code == 201
        alloc_id = alloc_resp.json()["id"]
        assert Decimal(str(alloc_resp.json()["quantity"])) == Decimal("20")
        assert alloc_resp.json()["status"] == "reserved"

        # Replay accept creates no second allocation
        alloc_replay = client.post(
            f"/api/v1/requests/{request_id}/accept",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "donor-acc-1"},
            json={"allocated_quantity": 20},
        )
        assert alloc_replay.status_code == 201
        assert alloc_replay.json()["id"] == alloc_id

        # Listing derives partially_allocated & exact address is now visible to NGO
        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        detail_post = client.get(f"/api/v1/donations/{listing_id}")
        assert detail_post.status_code == 200
        assert detail_post.json()["fulfilment_status"] == "partially_allocated"
        assert Decimal(str(detail_post.json()["quantity_available"])) == Decimal("30")
        assert detail_post.json()["exact_address"] is not None

        # NGO confirms reservation, then releases it (restoring quantity back to 50)
        confirmed = client.post(
            f"/api/v1/allocations/{alloc_id}/confirm",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "ngo-conf-1"},
        )
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "confirmed"

        # Donor cannot close listing while confirmed allocation is active
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        blocked_close = client.post(
            f"/api/v1/donations/{listing_id}/close",
            headers={"X-CSRF-Token": csrf},
        )
        assert blocked_close.status_code == 409

        # Release restores quantity
        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        released = client.post(
            f"/api/v1/allocations/{alloc_id}/release",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "ngo-rel-1"},
            json={"reason": "Vehicle breakdown"},
        )
        assert released.status_code == 200
        assert released.json()["status"] == "released"

        # Close listing and confirm closed listing cannot be requested
        client.cookies.set("rb_access", create_access_token(user_id=donor_user_id))
        closed = client.post(
            f"/api/v1/donations/{listing_id}/close",
            headers={"X-CSRF-Token": csrf},
            json={"reason": "Shift complete"},
        )
        assert closed.status_code == 200
        assert closed.json()["lifecycle_status"] == "closed"
        assert Decimal(str(closed.json()["quantity_available"])) == Decimal("50")

        client.cookies.set("rb_access", create_access_token(user_id=ngo_user_id))
        closed_req = client.post(
            f"/api/v1/donations/{listing_id}/requests",
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "ngo-req-closed"},
            json={"ngo_org_id": str(ngo_org_id), "requested_quantity": 10},
        )
        assert closed_req.status_code == 409
        assert closed_req.json()["error"]["code"] == "LISTING_NOT_REQUESTABLE"

    sync_engine.dispose()


@pytest.mark.skipif(
    not TEST_DB_URL,
    reason="TEST_DATABASE_URL or DATABASE_URL_DIRECT not set; skipping 50-way concurrency test.",
)
def test_50_way_allocation_concurrency_and_expiry_invariants() -> None:
    """docs/TESTING.md §2: 50 parallel accepts on qty=100 (10 each) -> 10 succeed."""
    sync_engine, session_factory = _setup_sync_and_async_db()

    donor_user_id = uuid.uuid4()
    donor_org_id = uuid.uuid4()
    listing_id = uuid.uuid4()
    request_ids: list[uuid.UUID] = []
    now = datetime.now(UTC)

    with sync_engine.begin() as conn:
        _insert_user(conn, donor_user_id, f"conc-donor-{donor_user_id.hex[:6]}@demo.local")
        _insert_org(conn, donor_org_id, org_type="donor", user_id=donor_user_id, status="approved")

        conn.execute(
            text(
                "INSERT INTO food_listings (id, ticket_code, donor_org_id, created_by, title, "
                "category, diet_type, quantity_total, quantity_available, unit, prepared_at, "
                "declared_last_consumption_at, pickup_start_at, pickup_end_at, lifecycle_status) "
                "VALUES (:id, :code, :donor, :uid, 'Concurrency Pulao', 'cooked_meal', 'Veg', "
                "100, 100, 'kg', :prep, :cons, :pstart, :pend, 'published')"
            ),
            {
                "id": listing_id,
                "code": f"RB-{uuid.uuid4().hex[:6].upper()}",
                "donor": donor_org_id,
                "uid": donor_user_id,
                "prep": now - timedelta(minutes=20),
                "cons": now + timedelta(hours=4),
                "pstart": now,
                "pend": now + timedelta(hours=2),
            },
        )

        for idx in range(50):
            ngo_user_id = uuid.uuid4()
            ngo_org_id = uuid.uuid4()
            req_id = uuid.uuid4()
            _insert_user(conn, ngo_user_id, f"conc-ngo-{idx}-{ngo_user_id.hex[:4]}@demo.local")
            _insert_org(conn, ngo_org_id, org_type="ngo", user_id=ngo_user_id, status="approved")
            conn.execute(
                text(
                    "INSERT INTO donation_requests (id, listing_id, ngo_org_id, requested_by, "
                    "requested_quantity, status) VALUES (:rid, :lid, :ngo, :uid, 10, 'pending')"
                ),
                {"rid": req_id, "lid": listing_id, "ngo": ngo_org_id, "uid": ngo_user_id},
            )
            request_ids.append(req_id)

    async def _run_concurrency_and_expiry() -> None:
        assert TEST_DB_URL is not None
        pooled_engine = create_async_engine(
            normalize_async_url(TEST_DB_URL),
            pool_size=10,
            max_overflow=5,
            pool_pre_ping=True,
        )
        pooled_factory = async_sessionmaker(
            pooled_engine, expire_on_commit=False, class_=AsyncSession
        )
        sem = asyncio.Semaphore(10)
        try:
            async with pooled_factory() as user_session:
                donor_user = await user_session.get(User, donor_user_id)
                assert donor_user is not None

            async def _accept_one(req_id: uuid.UUID, idx: int) -> str:
                async with sem:
                    async with pooled_factory() as session:
                        try:
                            await AllocationService(session).accept_request(
                                request_id=req_id,
                                user=donor_user,
                                payload=None,
                                idempotency_key=f"conc-key-{idx}",
                            )
                            return "ok"
                        except AppError as exc:
                            return exc.code

            results = await asyncio.gather(
                *[_accept_one(rid, i) for i, rid in enumerate(request_ids)]
            )
            assert results.count("ok") == 10
            assert results.count("LISTING_EXHAUSTED") == 40

            # Verify invariant: quantity_total = quantity_available + SUM(active allocations)
            with sync_engine.connect() as conn:
                row = conn.execute(
                    text(
                        "SELECT quantity_total, quantity_available "
                        "FROM food_listings WHERE id = :lid"
                    ),
                    {"lid": listing_id},
                ).one()
                alloc_sum = conn.execute(
                    text(
                        "SELECT COALESCE(SUM(quantity), 0) FROM allocations "
                        "WHERE listing_id = :lid "
                        "AND status IN ('reserved', 'confirmed', 'collected', 'distributed')"
                    ),
                    {"lid": listing_id},
                ).scalar_one()
                assert Decimal(str(row[1])) == Decimal("0")
                assert Decimal(str(row[0])) == Decimal(str(row[1])) + Decimal(str(alloc_sum))

                first_alloc_id = conn.execute(
                    text("SELECT id FROM allocations WHERE listing_id = :lid LIMIT 1"),
                    {"lid": listing_id},
                ).scalar_one()

            # Mark first allocation expired in DB and race release vs reservation expiry
            with sync_engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE allocations SET reservation_expires_at = :past WHERE id = :aid"
                    ),
                    {"past": now - timedelta(minutes=5), "aid": first_alloc_id},
                )

            async def _race_release() -> str:
                async with pooled_factory() as session:
                    try:
                        await AllocationService(session).release_allocation(
                            allocation_id=first_alloc_id,
                            user=donor_user,
                            reason="Concurrent release race",
                            idempotency_key="race-rel-1",
                        )
                        return "released"
                    except AppError as exc:
                        return exc.code

            async def _race_expire() -> int:
                async with pooled_factory() as session:
                    return await AllocationService(session).expire_stale_reservations()

            rel_res, _exp_count = await asyncio.gather(_race_release(), _race_expire())
            assert rel_res in ("released", "INVALID_ALLOCATION_TRANSITION")

            # Quantity restored exactly once (available == 10, never 20)
            with sync_engine.connect() as conn:
                alloc_status = conn.execute(
                    text("SELECT status FROM allocations WHERE id = :aid"),
                    {"aid": first_alloc_id},
                ).scalar_one()
                assert alloc_status == (
                    "released" if rel_res == "released" else "expired"
                )
                avail_after = conn.execute(
                    text("SELECT quantity_available FROM food_listings WHERE id = :lid"),
                    {"lid": listing_id},
                ).scalar_one()
                assert Decimal(str(avail_after)) == Decimal("10")

            # Mark listing past pickup_end_at & remaining allocations expired
            with sync_engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE allocations SET reservation_expires_at = :past "
                        "WHERE listing_id = :lid AND status = 'reserved'"
                    ),
                    {"past": now - timedelta(minutes=5), "lid": listing_id},
                )
                conn.execute(
                    text(
                        "UPDATE food_listings SET pickup_start_at = :ps, pickup_end_at = :pe "
                        "WHERE id = :lid"
                    ),
                    {
                        "ps": now - timedelta(hours=3),
                        "pe": now - timedelta(minutes=1),
                        "lid": listing_id,
                    },
                )

            async with pooled_factory() as sweep_session:
                sweep = await expire_reservations_and_listings(sweep_session)
                assert sweep["expired_reservations"] >= 9
                assert sweep["expired_listings"] >= 1

            with sync_engine.connect() as conn:
                final_row = conn.execute(
                    text(
                        "SELECT lifecycle_status, quantity_available "
                        "FROM food_listings WHERE id = :lid"
                    ),
                    {"lid": listing_id},
                ).one()
                assert final_row[0] == "expired"
                assert Decimal(str(final_row[1])) == Decimal("100")
        finally:
            await pooled_engine.dispose()

    asyncio.run(_run_concurrency_and_expiry())
    sync_engine.dispose()
