"""Read-only public DEMO snapshot endpoint (strictly DEMO-labelled rows, 30s cache).

Never returns real organizations, real users, exact addresses, phone numbers,
OTP codes, or tokens. Blocked in production unless APP_ENV is development/test.
"""

import time
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_db_session
from app.models.allocation import Allocation, DonationRequest
from app.models.delivery import Delivery
from app.models.identity import User
from app.models.listing import FoodListing, FoodSafetyRecord
from app.models.organization import Organization, VolunteerProfile
from app.policies.listings import compute_fulfilment_status, compute_urgency_level

router = APIRouter(prefix="/demo", tags=["demo"])

_DEMO_CACHE_TTL_SECONDS = 30.0
_demo_snapshot_cache: tuple[float, dict[str, Any]] | None = None


class DemoOrgSummary(BaseModel):
    id: str
    type: str
    display_name: str
    area_label: str
    public_lat: float | None
    public_lon: float | None
    verification_status: str


class DemoListingItem(BaseModel):
    id: str
    ticket_code: str
    donor_org_id: str
    donor_name: str
    title: str
    description: str | None
    category: str
    diet_type: str
    quantity_total: float
    quantity_available: float
    unit: str
    lifecycle_status: str
    fulfilment_status: str
    urgency_level: str
    area_label: str
    public_lat: float | None
    public_lon: float | None
    pickup_start_at: datetime
    pickup_end_at: datetime
    declared_last_consumption_at: datetime
    storage_condition: str | None
    allergens: list[str]
    handling_declaration: bool
    is_demo: bool = True


class DemoRequestItem(BaseModel):
    id: str
    listing_id: str
    ticket_code: str
    ngo_name: str
    requested_quantity: float
    unit: str
    status: str
    message: str | None


class DemoAllocationItem(BaseModel):
    id: str
    listing_id: str
    ticket_code: str
    ngo_name: str
    quantity: float
    unit: str
    status: str


class DemoDeliveryItem(BaseModel):
    id: str
    ticket_code: str
    listing_title: str
    pickup_area_label: str
    dropoff_area_label: str
    status: str
    collector_type: str


class DemoSnapshotResponse(BaseModel):
    is_demo: bool = True
    notice: str
    cached: bool
    server_time: datetime
    donors: list[DemoOrgSummary]
    ngos: list[DemoOrgSummary]
    volunteer_count: int
    listings: list[DemoListingItem]
    requests: list[DemoRequestItem]
    allocations: list[DemoAllocationItem]
    deliveries: list[DemoDeliveryItem]
    ledger: dict[str, float]


@router.get("/snapshot", response_model=DemoSnapshotResponse)
async def get_demo_snapshot(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DemoSnapshotResponse:
    """Return read-only, strictly DEMO-labelled data for the localhost /demo showcase."""
    global _demo_snapshot_cache
    settings = get_settings()
    if settings.APP_ENV in ("production", "staging"):
        raise AppError(
            code="DEMO_DISABLED",
            message="Public DEMO snapshot is disabled in staging and production.",
            status_code=404,
        )

    now_mono = time.monotonic()
    if (
        _demo_snapshot_cache is not None
        and (now_mono - _demo_snapshot_cache[0]) < _DEMO_CACHE_TTL_SECONDS
    ):
        cached_payload = dict(_demo_snapshot_cache[1])
        cached_payload["cached"] = True
        cached_payload["server_time"] = datetime.now(UTC)
        return DemoSnapshotResponse.model_validate(cached_payload)

    now = datetime.now(UTC)
    orgs = list(
        (
            await session.execute(
                select(Organization).where(Organization.display_name.ilike("DEMO %"))
            )
        )
        .scalars()
        .all()
    )
    org_by_id = {o.id: o for o in orgs}
    donors = [
        DemoOrgSummary(
            id=str(o.id),
            type=o.type,
            display_name=o.display_name,
            area_label=f"{o.city}, {o.state} (~1 km)",
            public_lat=o.public_lat,
            public_lon=o.public_lon,
            verification_status=o.verification_status,
        )
        for o in orgs
        if o.type == "donor"
    ]
    ngos = [
        DemoOrgSummary(
            id=str(o.id),
            type=o.type,
            display_name=o.display_name,
            area_label=f"{o.city}, {o.state} (~1 km)",
            public_lat=o.public_lat,
            public_lon=o.public_lon,
            verification_status=o.verification_status,
        )
        for o in orgs
        if o.type == "ngo"
    ]

    listing_rows = (
        await session.execute(
            select(FoodListing, FoodSafetyRecord)
            .outerjoin(FoodSafetyRecord, FoodSafetyRecord.listing_id == FoodListing.id)
            .where(FoodListing.ticket_code.like("RB-DEMO-%"))
            .order_by(FoodListing.ticket_code.asc())
        )
    ).all()

    listings: list[DemoListingItem] = []
    listing_by_id: dict[object, FoodListing] = {}
    for listing, safety in listing_rows:
        donor = org_by_id.get(listing.donor_org_id)
        if donor is None:
            continue
        listing_by_id[listing.id] = listing
        listings.append(
            DemoListingItem(
                id=str(listing.id),
                ticket_code=listing.ticket_code,
                donor_org_id=str(donor.id),
                donor_name=donor.display_name,
                title=listing.title,
                description=listing.description,
                category=listing.category,
                diet_type=listing.diet_type,
                quantity_total=float(listing.quantity_total),
                quantity_available=float(listing.quantity_available),
                unit=listing.unit,
                lifecycle_status=listing.lifecycle_status,
                fulfilment_status=compute_fulfilment_status(
                    quantity_total=Decimal(str(listing.quantity_total)),
                    quantity_available=Decimal(str(listing.quantity_available)),
                ),
                urgency_level=compute_urgency_level(
                    now=now,
                    pickup_start_at=listing.pickup_start_at,
                    pickup_end_at=listing.pickup_end_at,
                    lifecycle_status=listing.lifecycle_status,
                ),
                area_label=f"{donor.city}, {donor.state} (~1 km)",
                public_lat=donor.public_lat,
                public_lon=donor.public_lon,
                pickup_start_at=listing.pickup_start_at,
                pickup_end_at=listing.pickup_end_at,
                declared_last_consumption_at=listing.declared_last_consumption_at,
                storage_condition=safety.storage_condition if safety else None,
                allergens=list(safety.allergens) if safety else [],
                handling_declaration=bool(safety and safety.handling_declaration),
            )
        )

    listing_ids = list(listing_by_id.keys())
    requests: list[DemoRequestItem] = []
    allocations: list[DemoAllocationItem] = []
    deliveries: list[DemoDeliveryItem] = []
    posted = 0.0
    requested = 0.0
    allocated = 0.0
    collected = 0.0
    distributed = 0.0

    for item in listings:
        if item.lifecycle_status not in ("draft", "cancelled"):
            posted += item.quantity_total

    if listing_ids:
        req_rows = list(
            (
                await session.execute(
                    select(DonationRequest).where(DonationRequest.listing_id.in_(listing_ids))
                )
            )
            .scalars()
            .all()
        )
        for r in req_rows:
            l_obj = listing_by_id.get(r.listing_id)
            ngo_obj = org_by_id.get(r.ngo_org_id)
            if l_obj is None or ngo_obj is None:
                continue
            if r.status != "cancelled":
                requested += float(r.requested_quantity)
            requests.append(
                DemoRequestItem(
                    id=str(r.id),
                    listing_id=str(r.listing_id),
                    ticket_code=l_obj.ticket_code,
                    ngo_name=ngo_obj.display_name,
                    requested_quantity=float(r.requested_quantity),
                    unit=l_obj.unit,
                    status=r.status,
                    message=r.message,
                )
            )

        alloc_rows = list(
            (
                await session.execute(
                    select(Allocation).where(Allocation.listing_id.in_(listing_ids))
                )
            )
            .scalars()
            .all()
        )
        alloc_by_id = {a.id: a for a in alloc_rows}
        for a in alloc_rows:
            l_obj = listing_by_id.get(a.listing_id)
            ngo_obj = org_by_id.get(a.ngo_org_id)
            if l_obj is None or ngo_obj is None:
                continue
            if a.status in ("reserved", "confirmed", "collected", "distributed"):
                allocated += float(a.quantity)
            if a.collected_at is not None:
                collected += float(a.quantity)
            if a.distributed_at is not None:
                distributed += float(a.quantity)
            allocations.append(
                DemoAllocationItem(
                    id=str(a.id),
                    listing_id=str(a.listing_id),
                    ticket_code=l_obj.ticket_code,
                    ngo_name=ngo_obj.display_name,
                    quantity=float(a.quantity),
                    unit=l_obj.unit,
                    status=a.status,
                )
            )

        if alloc_by_id:
            deliv_rows = list(
                (
                    await session.execute(
                        select(Delivery).where(Delivery.allocation_id.in_(list(alloc_by_id.keys())))
                    )
                )
                .scalars()
                .all()
            )
            for d in deliv_rows:
                a_obj = alloc_by_id.get(d.allocation_id)
                l_obj = listing_by_id.get(a_obj.listing_id) if a_obj else None
                donor_obj = org_by_id.get(l_obj.donor_org_id) if l_obj else None
                ngo_obj = org_by_id.get(a_obj.ngo_org_id) if a_obj else None
                if not (a_obj and l_obj and donor_obj and ngo_obj):
                    continue
                deliveries.append(
                    DemoDeliveryItem(
                        id=str(d.id),
                        ticket_code=l_obj.ticket_code,
                        listing_title=l_obj.title,
                        pickup_area_label=f"{donor_obj.city}, {donor_obj.state} (~1 km)",
                        dropoff_area_label=f"{ngo_obj.city}, {ngo_obj.state} (~1 km)",
                        status=d.status,
                        collector_type=d.collector_type,
                    )
                )

    vol_count = len(
        list(
            (
                await session.execute(
                    select(VolunteerProfile.user_id)
                    .join(User, User.id == VolunteerProfile.user_id)
                    .where(
                        VolunteerProfile.verification_status == "approved",
                        User.email.like("demo-%@demo.local"),
                    )
                )
            )
            .scalars()
            .all()
        )
    )

    payload: dict[str, Any] = {
        "is_demo": True,
        "notice": (
            "Synthetic DEMO records only. No real partners, food-safety certifications, "
            "or private addresses are exposed."
        ),
        "cached": False,
        "server_time": now,
        "donors": [d.model_dump() for d in donors],
        "ngos": [n.model_dump() for n in ngos],
        "volunteer_count": vol_count,
        "listings": [item.model_dump() for item in listings],
        "requests": [r.model_dump() for r in requests],
        "allocations": [a.model_dump() for a in allocations],
        "deliveries": [d.model_dump() for d in deliveries],
        "ledger": {
            "posted": round(posted, 2),
            "requested": round(requested, 2),
            "allocated": round(allocated, 2),
            "collected": round(collected, 2),
            "distributed": round(distributed, 2),
        },
    }
    _demo_snapshot_cache = (now_mono, payload)
    return DemoSnapshotResponse.model_validate(payload)
