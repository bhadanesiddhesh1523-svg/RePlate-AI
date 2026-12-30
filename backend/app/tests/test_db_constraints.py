import os
import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.db.session import normalize_async_url

TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL_DIRECT")

pytestmark = pytest.mark.skipif(
    not TEST_DB_URL,
    reason=(
        "TEST_DATABASE_URL or DATABASE_URL_DIRECT not set; "
        "skipping PostgreSQL constraint tests."
    ),
)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    assert TEST_DB_URL is not None
    engine = create_engine(normalize_async_url(TEST_DB_URL))
    with engine.connect() as conn:
        tx = conn.begin()
        session = Session(bind=conn)
        try:
            yield session
        finally:
            session.close()
            tx.rollback()
    engine.dispose()


def _seed_user_and_orgs(session: Session) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    user_id = uuid.uuid4()
    donor_id = uuid.uuid4()
    ngo_id = uuid.uuid4()
    session.execute(
        text(
            "INSERT INTO users (id, email, display_name) "
            "VALUES (:id, :email, 'Demo User')"
        ),
        {"id": user_id, "email": f"{user_id}@demo.local"},
    )
    session.execute(
        text(
            "INSERT INTO organizations (id, type, donor_kind, legal_name, display_name, "
            "address_line, city, state, postal_code, verification_status) "
            "VALUES (:id, 'donor', 'restaurant', 'Demo Donor', 'Demo Donor', "
            "'123 Road', 'Nashik', 'MH', '422001', 'approved')"
        ),
        {"id": donor_id},
    )
    session.execute(
        text(
            "INSERT INTO organizations (id, type, legal_name, display_name, "
            "address_line, city, state, postal_code, verification_status) "
            "VALUES (:id, 'ngo', 'Demo NGO', 'Demo NGO', '456 Road', "
            "'Nashik', 'MH', '422002', 'approved')"
        ),
        {"id": ngo_id},
    )
    session.flush()
    return user_id, donor_id, ngo_id


def test_listing_quantity_and_deadline_constraints(db_session: Session) -> None:
    user_id, donor_id, _ = _seed_user_and_orgs(db_session)
    now = datetime.now(UTC)

    # quantity_available < 0 must fail
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(
                text(
                    "INSERT INTO food_listings (id, ticket_code, donor_org_id, created_by, title, "
                    "category, diet_type, quantity_total, quantity_available, unit, prepared_at, "
                    "declared_last_consumption_at, pickup_start_at, pickup_end_at) "
                    "VALUES (:id, :code, :donor, :user, 'Rice', 'cooked', 'veg', 10, -1, 'kg', "
                    ":prep, :cons, :pstart, :pend)"
                ),
                {
                    "id": uuid.uuid4(),
                    "code": f"RB-{uuid.uuid4().hex[:6]}",
                    "donor": donor_id,
                    "user": user_id,
                    "prep": now - timedelta(hours=1),
                    "cons": now + timedelta(hours=4),
                    "pstart": now,
                    "pend": now + timedelta(hours=2),
                },
            )

    # pickup_end_at > declared_last_consumption_at must fail
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(
                text(
                    "INSERT INTO food_listings (id, ticket_code, donor_org_id, created_by, title, "
                    "category, diet_type, quantity_total, quantity_available, unit, prepared_at, "
                    "declared_last_consumption_at, pickup_start_at, pickup_end_at) "
                    "VALUES (:id, :code, :donor, :user, 'Rice', 'cooked', 'veg', 10, 10, 'kg', "
                    ":prep, :cons, :pstart, :pend)"
                ),
                {
                    "id": uuid.uuid4(),
                    "code": f"RB-{uuid.uuid4().hex[:6]}",
                    "donor": donor_id,
                    "user": user_id,
                    "prep": now - timedelta(hours=1),
                    "cons": now + timedelta(hours=2),
                    "pstart": now,
                    "pend": now + timedelta(hours=3),
                },
            )


def test_one_pending_request_per_listing_and_ngo(db_session: Session) -> None:
    user_id, donor_id, ngo_id = _seed_user_and_orgs(db_session)
    now = datetime.now(UTC)
    listing_id = uuid.uuid4()
    db_session.execute(
        text(
            "INSERT INTO food_listings (id, ticket_code, donor_org_id, created_by, title, "
            "category, diet_type, quantity_total, quantity_available, unit, prepared_at, "
            "declared_last_consumption_at, pickup_start_at, pickup_end_at, lifecycle_status) "
            "VALUES (:id, :code, :donor, :user, 'Dal', 'cooked', 'veg', 10, 10, 'kg', "
            ":prep, :cons, :pstart, :pend, 'published')"
        ),
        {
            "id": listing_id,
            "code": f"RB-{uuid.uuid4().hex[:6]}",
            "donor": donor_id,
            "user": user_id,
            "prep": now - timedelta(hours=1),
            "cons": now + timedelta(hours=4),
            "pstart": now,
            "pend": now + timedelta(hours=2),
        },
    )
    db_session.execute(
        text(
            "INSERT INTO donation_requests "
            "(id, listing_id, ngo_org_id, requested_by, requested_quantity, status) "
            "VALUES (:id, :lid, :ngo, :user, 5, 'pending')"
        ),
        {"id": uuid.uuid4(), "lid": listing_id, "ngo": ngo_id, "user": user_id},
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(
                text(
                    "INSERT INTO donation_requests "
            "(id, listing_id, ngo_org_id, requested_by, requested_quantity, status) "
                    "VALUES (:id, :lid, :ngo, :user, 4, 'pending')"
                ),
                {"id": uuid.uuid4(), "lid": listing_id, "ngo": ngo_id, "user": user_id},
            )


def test_audit_logs_is_append_only(db_session: Session) -> None:
    log_id = uuid.uuid4()
    entity_id = uuid.uuid4()
    db_session.execute(
        text(
            "INSERT INTO audit_logs (id, entity_type, entity_id, action) "
            "VALUES (:id, 'listing', :eid, 'published')"
        ),
        {"id": log_id, "eid": entity_id},
    )

    with pytest.raises(DBAPIError):
        with db_session.begin_nested():
            db_session.execute(
                text("UPDATE audit_logs SET action = 'tampered' WHERE id = :id"),
                {"id": log_id},
            )

    with pytest.raises(DBAPIError):
        with db_session.begin_nested():
            db_session.execute(
                text("DELETE FROM audit_logs WHERE id = :id"),
                {"id": log_id},
            )


def test_idempotency_key_uniqueness(db_session: Session) -> None:
    user_id, _, _ = _seed_user_and_orgs(db_session)
    expires = datetime.now(UTC) + timedelta(hours=24)
    db_session.execute(
        text(
            "INSERT INTO idempotency_keys (id, user_id, endpoint, key, request_hash, "
            "response_status, response_body, expires_at) "
            "VALUES (:id, :uid, '/api/v1/requests/1/accept', 'idem-1', 'hash-a', 200, '{}', :exp)"
        ),
        {"id": uuid.uuid4(), "uid": user_id, "exp": expires},
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(
                text(
                    "INSERT INTO idempotency_keys (id, user_id, endpoint, key, request_hash, "
                    "response_status, response_body, expires_at) "
                    "VALUES (:id, :uid, '/api/v1/requests/1/accept', 'idem-1', "
                    "'hash-a', 200, '{}', :exp)"
                ),
                {"id": uuid.uuid4(), "uid": user_id, "exp": expires},
            )
