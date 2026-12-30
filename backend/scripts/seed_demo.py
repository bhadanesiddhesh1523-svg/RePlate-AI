"""Development-only DEMO seed script (refuses to run in staging/production).

Seeds clearly labelled DEMO donors, NGOs, volunteer, food listings, safety
declarations, requests, allocations, and a pickup delivery for local testing.

Usage (development only):
    ALLOW_DEMO_SEED=true python scripts/seed_demo.py
"""

from __future__ import annotations

import os
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

_BACKEND_ROOT = str(Path(__file__).resolve().parents[1])
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from app.core.config import get_settings  # noqa: E402
from app.db.session import normalize_async_url  # noqa: E402
from app.models.allocation import Allocation, DonationRequest  # noqa: E402
from app.models.delivery import Delivery, DeliveryEvent  # noqa: E402
from app.models.identity import User  # noqa: E402
from app.models.listing import FoodListing, FoodSafetyRecord  # noqa: E402
from app.models.organization import (  # noqa: E402
    Organization,
    OrganizationMember,
    VolunteerProfile,
)
from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

DEMO_DONOR_EMAIL = "demo-donor@demo.local"
DEMO_DONOR2_EMAIL = "demo-donor-2@demo.local"
DEMO_NGO_EMAIL = "demo-ngo@demo.local"
DEMO_NGO2_EMAIL = "demo-ngo-2@demo.local"
DEMO_VOLUNTEER_EMAIL = "demo-volunteer@demo.local"
DEMO_DONOR_NAME = "DEMO Kitchen Nashik"
DEMO_DONOR2_NAME = "DEMO Hotel Panchavati"
DEMO_NGO_NAME = "DEMO Shelter Trust"
DEMO_NGO2_NAME = "DEMO Annadaan Collective"


@dataclass(frozen=True)
class _ListingSpec:
    ticket_code: str
    donor: Organization
    creator: User
    title: str
    description: str
    category: str
    diet_type: str
    total: float
    available: float
    unit: str
    prep_off: int
    start_off: int
    end_off: int
    cons_off: int
    status: str
    storage: str
    allergens: tuple[str, ...]
    packaged: bool


def assert_demo_seed_allowed() -> None:
    """Strictly block demo seeding outside explicit development opt-in."""
    env = os.environ.get("APP_ENV") or get_settings().APP_ENV
    if env in ("production", "staging"):
        raise RuntimeError(f"Refusing to run demo seed script in APP_ENV={env}.")
    if env != "development":
        raise RuntimeError(f"Demo seed script requires APP_ENV=development (got {env!r}).")
    allow_flag = (os.environ.get("ALLOW_DEMO_SEED") or "").strip().lower()
    if allow_flag not in ("1", "true", "yes"):
        raise RuntimeError("Set ALLOW_DEMO_SEED=true in development to run demo seeding.")


def verify_no_demo_data(database_url: str) -> list[str]:
    """Return any detected DEMO user or organization markers in the target database."""
    engine = create_engine(normalize_async_url(database_url))
    findings: list[str] = []
    try:
        with Session(engine) as session:
            demo_users = session.scalars(
                select(User.email).where(User.email.ilike("%@demo.local"))
            ).all()
            findings.extend(f"user:{email}" for email in demo_users)

            demo_orgs = session.scalars(
                select(Organization.display_name).where(
                    Organization.display_name.ilike("DEMO %")
                )
            ).all()
            findings.extend(f"organization:{name}" for name in demo_orgs)
    finally:
        engine.dispose()
    return findings


def _get_or_create_user(session: Session, email: str, display_name: str) -> User:
    existing = session.scalar(select(User).where(User.email == email))
    if existing is not None:
        return existing
    user = User(
        id=uuid.uuid4(),
        email=email,
        display_name=display_name,
        preferred_language="en",
        status="active",
        is_platform_admin=False,
    )
    session.add(user)
    session.flush()
    return user


def _get_or_create_org(
    session: Session,
    *,
    display_name: str,
    org_type: str,
    donor_kind: str | None,
    address_line: str,
    postal_code: str,
    lat: float,
    lon: float,
    public_lat: float,
    public_lon: float,
    owner: User,
    verification_status: str = "approved",
) -> Organization:
    existing = session.scalar(
        select(Organization).where(Organization.display_name == display_name)
    )
    if existing is not None:
        return existing
    org = Organization(
        id=uuid.uuid4(),
        type=org_type,
        donor_kind=donor_kind,
        legal_name=f"{display_name} (Seeded)",
        display_name=display_name,
        address_line=address_line,
        city="Nashik",
        state="Maharashtra",
        postal_code=postal_code,
        lat=lat,
        lon=lon,
        public_lat=public_lat,
        public_lon=public_lon,
        verification_status=verification_status,
        verified_at=datetime.now(UTC) if verification_status == "approved" else None,
    )
    session.add(org)
    session.flush()
    session.add(
        OrganizationMember(
            id=uuid.uuid4(),
            organization_id=org.id,
            user_id=owner.id,
            membership_role="owner",
            active=True,
        )
    )
    session.flush()
    return org


def seed_demo_records(database_url: str) -> dict[str, int]:
    """Idempotently insert clearly labelled DEMO records for local testing."""
    assert_demo_seed_allowed()
    engine = create_engine(normalize_async_url(database_url))
    now = datetime.now(UTC)
    counts = {"orgs": 0, "listings": 0, "requests": 0, "allocations": 0, "deliveries": 0}
    try:
        with Session(engine) as session:
            donor1_u = _get_or_create_user(session, DEMO_DONOR_EMAIL, "DEMO Donor Staff")
            donor2_u = _get_or_create_user(session, DEMO_DONOR2_EMAIL, "DEMO Hotel Manager")
            ngo1_u = _get_or_create_user(session, DEMO_NGO_EMAIL, "DEMO NGO Coordinator")
            ngo2_u = _get_or_create_user(session, DEMO_NGO2_EMAIL, "DEMO Annadaan Lead")
            vol_u = _get_or_create_user(
                session, DEMO_VOLUNTEER_EMAIL, "DEMO Volunteer R. Deshmukh"
            )

            donor1 = _get_or_create_org(
                session,
                display_name=DEMO_DONOR_NAME,
                org_type="donor",
                donor_kind="restaurant",
                address_line="DEMO Address — College Road",
                postal_code="422005",
                lat=20.0063,
                lon=73.7611,
                public_lat=20.01,
                public_lon=73.76,
                owner=donor1_u,
            )
            donor2 = _get_or_create_org(
                session,
                display_name=DEMO_DONOR2_NAME,
                org_type="donor",
                donor_kind="hotel",
                address_line="DEMO Address — Panchavati",
                postal_code="422003",
                lat=20.0112,
                lon=73.7924,
                public_lat=20.01,
                public_lon=73.79,
                owner=donor2_u,
            )
            ngo1 = _get_or_create_org(
                session,
                display_name=DEMO_NGO_NAME,
                org_type="ngo",
                donor_kind=None,
                address_line="DEMO Address — Panchavati",
                postal_code="422003",
                lat=20.0094,
                lon=73.7945,
                public_lat=20.01,
                public_lon=73.79,
                owner=ngo1_u,
            )
            ngo2 = _get_or_create_org(
                session,
                display_name=DEMO_NGO2_NAME,
                org_type="ngo",
                donor_kind=None,
                address_line="DEMO Address — Gangapur Road",
                postal_code="422013",
                lat=20.0180,
                lon=73.7510,
                public_lat=20.02,
                public_lon=73.75,
                owner=ngo2_u,
            )
            counts["orgs"] = 4

            if session.get(VolunteerProfile, vol_u.id) is None:
                session.add(
                    VolunteerProfile(
                        user_id=vol_u.id,
                        service_radius_km=12.0,
                        has_vehicle=True,
                        coarse_lat=20.01,
                        coarse_lon=73.77,
                        availability={"available": True, "label": "DEMO evening slot"},
                        verification_status="approved",
                    )
                )
                session.flush()

            listing_specs = [
                _ListingSpec(
                    ticket_code="RB-DEMO-101",
                    donor=donor1,
                    creator=donor1_u,
                    title="DEMO Steamed rice & dal tadka",
                    description="Synthetic DEMO listing from lunch buffet.",
                    category="cooked_meal",
                    diet_type="Veg",
                    total=25.0,
                    available=15.0,
                    unit="kg",
                    prep_off=-40,
                    start_off=-15,
                    end_off=180,
                    cons_off=260,
                    status="published",
                    storage="Hot-held covered steel vessels (DEMO)",
                    allergens=("dairy",),
                    packaged=False,
                ),
                _ListingSpec(
                    ticket_code="RB-DEMO-102",
                    donor=donor1,
                    creator=donor1_u,
                    title="DEMO Chapati & mixed veg curry",
                    description="Synthetic DEMO listing nearing tight pickup window.",
                    category="cooked_meal",
                    diet_type="Veg",
                    total=18.0,
                    available=18.0,
                    unit="kg",
                    prep_off=-60,
                    start_off=-30,
                    end_off=65,
                    cons_off=130,
                    status="published",
                    storage="Insulated thermal box (DEMO)",
                    allergens=("gluten",),
                    packaged=False,
                ),
                _ListingSpec(
                    ticket_code="RB-DEMO-103",
                    donor=donor2,
                    creator=donor2_u,
                    title="DEMO Sealed dinner boxes",
                    description="Synthetic DEMO critical-window packaged meals.",
                    category="packaged_food",
                    diet_type="Mixed",
                    total=24.0,
                    available=12.0,
                    unit="pack",
                    prep_off=-90,
                    start_off=-60,
                    end_off=25,
                    cons_off=90,
                    status="published",
                    storage="Ambient dry rack, original label intact (DEMO)",
                    allergens=(),
                    packaged=True,
                ),
                _ListingSpec(
                    ticket_code="RB-DEMO-104",
                    donor=donor2,
                    creator=donor2_u,
                    title="DEMO Morning bakery loaves",
                    description="Synthetic DEMO completed rescue for journey preview.",
                    category="bakery",
                    diet_type="Vegan",
                    total=20.0,
                    available=0.0,
                    unit="pack",
                    prep_off=-240,
                    start_off=-180,
                    end_off=-60,
                    cons_off=180,
                    status="closed",
                    storage="Sealed food-grade crates (DEMO)",
                    allergens=("gluten",),
                    packaged=True,
                ),
            ]

            listings_by_code: dict[str, FoodListing] = {}
            for spec in listing_specs:
                existing = session.scalar(
                    select(FoodListing).where(FoodListing.ticket_code == spec.ticket_code)
                )
                if existing is not None:
                    if existing.ticket_code != "RB-DEMO-104":
                        existing.prepared_at = now + timedelta(minutes=spec.prep_off)
                        existing.pickup_start_at = now + timedelta(minutes=spec.start_off)
                        existing.pickup_end_at = now + timedelta(minutes=spec.end_off)
                        existing.declared_last_consumption_at = now + timedelta(
                            minutes=spec.cons_off
                        )
                    listings_by_code[spec.ticket_code] = existing
                    continue

                listing = FoodListing(
                    id=uuid.uuid4(),
                    ticket_code=spec.ticket_code,
                    donor_org_id=spec.donor.id,
                    created_by=spec.creator.id,
                    title=spec.title,
                    description=spec.description,
                    category=spec.category,
                    diet_type=spec.diet_type,
                    quantity_total=spec.total,
                    quantity_available=spec.available,
                    unit=spec.unit,
                    prepared_at=now + timedelta(minutes=spec.prep_off),
                    declared_last_consumption_at=now + timedelta(minutes=spec.cons_off),
                    pickup_start_at=now + timedelta(minutes=spec.start_off),
                    pickup_end_at=now + timedelta(minutes=spec.end_off),
                    storage_notes=spec.storage,
                    lifecycle_status=spec.status,
                    published_at=now + timedelta(minutes=spec.start_off),
                )
                session.add(listing)
                session.flush()
                session.add(
                    FoodSafetyRecord(
                        id=uuid.uuid4(),
                        listing_id=listing.id,
                        food_source=spec.donor.display_name,
                        preparation_at=listing.prepared_at,
                        last_consumption_at=listing.declared_last_consumption_at,
                        allergens=list(spec.allergens),
                        allergens_known=True,
                        storage_condition=spec.storage,
                        handling_declaration=True,
                        is_packaged=spec.packaged,
                        declaration_accepted_at=now,
                        declared_by=spec.creator.id,
                    )
                )
                listings_by_code[listing.ticket_code] = listing
            counts["listings"] = len(listings_by_code)

            l101 = listings_by_code["RB-DEMO-101"]
            l102 = listings_by_code["RB-DEMO-102"]
            l103 = listings_by_code["RB-DEMO-103"]
            l104 = listings_by_code["RB-DEMO-104"]

            def _ensure_req(
                listing: FoodListing,
                ngo: Organization,
                user: User,
                qty: float,
                status: str,
                msg: str,
            ) -> DonationRequest:
                req = session.scalar(
                    select(DonationRequest).where(
                        DonationRequest.listing_id == listing.id,
                        DonationRequest.ngo_org_id == ngo.id,
                    )
                )
                if req is not None:
                    return req
                req = DonationRequest(
                    id=uuid.uuid4(),
                    listing_id=listing.id,
                    ngo_org_id=ngo.id,
                    requested_by=user.id,
                    requested_quantity=qty,
                    status=status,
                    message=msg,
                    decided_at=now if status != "pending" else None,
                )
                session.add(req)
                session.flush()
                return req

            r1 = _ensure_req(l101, ngo1, ngo1_u, 10.0, "accepted", "DEMO pickup for evening meal")
            _ensure_req(l102, ngo2, ngo2_u, 12.0, "pending", "DEMO request awaiting donor review")
            r3 = _ensure_req(l103, ngo2, ngo2_u, 12.0, "accepted", "DEMO urgent sealed box pickup")
            r4 = _ensure_req(l104, ngo1, ngo1_u, 20.0, "accepted", "DEMO completed morning rescue")
            counts["requests"] = 4

            def _ensure_alloc(
                listing: FoodListing,
                ngo: Organization,
                req: DonationRequest,
                qty: float,
                status: str,
            ) -> Allocation:
                alloc = session.scalar(
                    select(Allocation).where(Allocation.request_id == req.id)
                )
                if alloc is not None:
                    return alloc
                alloc = Allocation(
                    id=uuid.uuid4(),
                    listing_id=listing.id,
                    ngo_org_id=ngo.id,
                    request_id=req.id,
                    quantity=qty,
                    status=status,
                    reservation_expires_at=now + timedelta(minutes=30),
                    reserved_at=now - timedelta(minutes=25),
                    confirmed_at=now - timedelta(minutes=15) if status != "reserved" else None,
                    collected_at=now - timedelta(minutes=10)
                    if status in ("collected", "distributed")
                    else None,
                    distributed_at=now - timedelta(minutes=5) if status == "distributed" else None,
                )
                session.add(alloc)
                session.flush()
                return alloc

            a1 = _ensure_alloc(l101, ngo1, r1, 10.0, "confirmed")
            _ensure_alloc(l103, ngo2, r3, 12.0, "reserved")
            _ensure_alloc(l104, ngo1, r4, 20.0, "collected")
            counts["allocations"] = 3

            existing_deliv = session.scalar(
                select(Delivery).where(Delivery.allocation_id == a1.id)
            )
            if existing_deliv is None:
                deliv = Delivery(
                    id=uuid.uuid4(),
                    allocation_id=a1.id,
                    collector_type="volunteer",
                    volunteer_id=vol_u.id,
                    status="accepted_by_volunteer",
                    assigned_at=now - timedelta(minutes=12),
                    accepted_at=now - timedelta(minutes=8),
                )
                session.add(deliv)
                session.flush()
                session.add_all(
                    [
                        DeliveryEvent(
                            id=uuid.uuid4(),
                            delivery_id=deliv.id,
                            event_type="assigned",
                            actor_id=ngo1_u.id,
                            note="DEMO volunteer assigned",
                        ),
                        DeliveryEvent(
                            id=uuid.uuid4(),
                            delivery_id=deliv.id,
                            event_type="accepted_by_volunteer",
                            actor_id=vol_u.id,
                            note="DEMO volunteer en route",
                        ),
                    ]
                )
            counts["deliveries"] = 1

            session.commit()
    finally:
        engine.dispose()
    return counts


def main() -> int:
    try:
        assert_demo_seed_allowed()
    except RuntimeError as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1

    settings = get_settings()
    db_url = (
        os.environ.get("DATABASE_URL_DIRECT")
        or settings.DATABASE_URL_DIRECT
        or settings.DATABASE_URL
    )
    if not db_url:
        print("ERROR: Set DATABASE_URL_DIRECT or DATABASE_URL before seeding.", file=sys.stderr)
        return 1
    counts = seed_demo_records(db_url)
    print(f"Seeded DEMO records (development only): {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
