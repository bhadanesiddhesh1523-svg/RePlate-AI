from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.allocation import Allocation, DonationRequest
from app.models.delivery import Delivery
from app.models.listing import FoodListing, FoodSafetyRecord
from app.models.operations import AppConfig
from app.models.organization import NgoPreference, Organization
from app.policies.escalation import (
    is_listing_reopenable,
    merge_escalation_policy,
)
from app.policies.location import haversine_km, passes_matching_feasibility
from app.repositories.audit_repo import AuditRepository
from app.schemas.phase9 import AlternateNgoSuggestion
from app.services.notification_service import (
    notify_org_members_idempotent,
    notify_user_idempotent,
)


class EscalationService:
    """Configurable rescue escalation, alternate-NGO suggestions, and pickup reminders."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    async def get_policy(self) -> dict[str, int]:
        cfg = await self.session.get(AppConfig, "escalation_policy")
        return merge_escalation_policy(cfg.value if cfg else None)

    async def suggest_alternate_ngos(
        self,
        *,
        listing: FoodListing,
        donor_org: Organization,
        safety: FoodSafetyRecord | None,
        max_results: int = 3,
        now: datetime | None = None,
    ) -> list[AlternateNgoSuggestion]:
        ts = now or datetime.now(UTC)
        if not is_listing_reopenable(listing.lifecycle_status):
            return []

        excluded_stmt = select(DonationRequest.ngo_org_id).where(
            DonationRequest.listing_id == listing.id,
            DonationRequest.status.in_(("pending", "accepted", "rejected")),
        )
        excluded_ids = set((await self.session.execute(excluded_stmt)).scalars().all())

        alloc_stmt = select(Allocation.ngo_org_id).where(
            Allocation.listing_id == listing.id,
            Allocation.status.in_(("reserved", "confirmed", "collected", "distributed")),
        )
        excluded_ids.update((await self.session.execute(alloc_stmt)).scalars().all())

        ngo_rows = (
            await self.session.execute(
                select(Organization, NgoPreference)
                .outerjoin(NgoPreference, NgoPreference.organization_id == Organization.id)
                .where(
                    Organization.type == "ngo",
                    Organization.verification_status == "approved",
                )
            )
        ).all()

        settings = get_settings()
        donor_lat = donor_org.lat if donor_org.lat is not None else donor_org.public_lat
        donor_lon = donor_org.lon if donor_org.lon is not None else donor_org.public_lon

        candidates: list[AlternateNgoSuggestion] = []
        for ngo, pref in ngo_rows:
            if ngo.id in excluded_ids:
                continue
            ngo_lat = ngo.lat if ngo.lat is not None else ngo.public_lat
            ngo_lon = ngo.lon if ngo.lon is not None else ngo.public_lon
            dist_km: float | None = None
            if (
                donor_lat is not None
                and donor_lon is not None
                and ngo_lat is not None
                and ngo_lon is not None
            ):
                dist_km = haversine_km(donor_lat, donor_lon, ngo_lat, ngo_lon)

            radius = pref.service_radius_km if pref else 25.0
            feasible, _ = passes_matching_feasibility(
                now=ts,
                lifecycle_status=listing.lifecycle_status,
                pickup_end_at=listing.pickup_end_at,
                declared_last_consumption_at=listing.declared_last_consumption_at,
                quantity_available=Decimal(str(listing.quantity_available)),
                donor_approved=donor_org.verification_status == "approved",
                ngo_approved=True,
                listing_diet=listing.diet_type,
                ngo_accepted_diets=pref.accepted_diets if pref else [],
                handling_declaration=bool(safety and safety.handling_declaration),
                prep_buffer_minutes=settings.PREP_BUFFER_MINUTES,
                transit_buffer_minutes=settings.TRANSIT_BUFFER_MINUTES,
                distance_km=dist_km,
                ngo_service_radius_km=radius if dist_km is not None else None,
            )
            if not feasible:
                continue
            candidates.append(
                AlternateNgoSuggestion(
                    ngo_org_id=ngo.id,
                    display_name=ngo.display_name,
                    city=ngo.city,
                    distance_km=dist_km,
                    service_radius_km=radius,
                )
            )

        candidates.sort(
            key=lambda item: (item.distance_km is None, item.distance_km or 9999.0)
        )
        return candidates[:max_results]

    async def escalate_stalled(self) -> int:
        """Escalate stalled requests, urgent unclaimed listings, and unaccepted deliveries."""
        policy = await self.get_policy()
        now = datetime.now(UTC)
        notified = 0

        # 1. Stalled pending requests on active published listings only (never closed/expired)
        req_cutoff = now - timedelta(minutes=policy["stalled_request_minutes"])
        stalled_reqs = (
            await self.session.execute(
                select(DonationRequest, FoodListing)
                .join(FoodListing, FoodListing.id == DonationRequest.listing_id)
                .where(
                    DonationRequest.status == "pending",
                    DonationRequest.created_at <= req_cutoff,
                    FoodListing.lifecycle_status == "published",
                    FoodListing.pickup_end_at > now,
                )
            )
        ).all()
        for req, listing in stalled_reqs:
            sent = await notify_org_members_idempotent(
                self.session,
                org_id=listing.donor_org_id,
                notif_type="stalled_request_escalation",
                payload={
                    "listing_id": str(listing.id),
                    "ticket_code": listing.ticket_code,
                    "request_id": str(req.id),
                    "message": (
                        f"Pending NGO request on {listing.ticket_code} awaits donor decision."
                    ),
                },
                dedupe_key=f"stalled_req:{req.id}",
            )
            if sent:
                notified += sent
                await self.audit.record(
                    actor_id=None,
                    entity_type="donation_request",
                    entity_id=req.id,
                    action="escalated_stalled_request",
                    after={"listing_id": str(listing.id)},
                )

        # 2. Urgent listings with remaining unallocated quantity -> notify alternate NGOs
        urgent_cutoff = now + timedelta(minutes=policy["unclaimed_urgent_minutes"])
        urgent_rows = (
            await self.session.execute(
                select(FoodListing, Organization, FoodSafetyRecord)
                .join(Organization, Organization.id == FoodListing.donor_org_id)
                .outerjoin(FoodSafetyRecord, FoodSafetyRecord.listing_id == FoodListing.id)
                .where(
                    FoodListing.lifecycle_status == "published",
                    FoodListing.pickup_end_at > now,
                    FoodListing.pickup_end_at <= urgent_cutoff,
                    FoodListing.quantity_available > 0,
                    Organization.verification_status == "approved",
                )
            )
        ).all()
        for listing, donor_org, safety in urgent_rows:
            alternates = await self.suggest_alternate_ngos(
                listing=listing,
                donor_org=donor_org,
                safety=safety,
                max_results=policy["max_alternate_ngos"],
                now=now,
            )
            for alt in alternates:
                sent_alt = await notify_org_members_idempotent(
                    self.session,
                    org_id=alt.ngo_org_id,
                    notif_type="alternate_ngo_opportunity",
                    payload={
                        "listing_id": str(listing.id),
                        "ticket_code": listing.ticket_code,
                        "title": listing.title,
                        "distance_km": alt.distance_km,
                        "message": f"Urgent surplus {listing.ticket_code} available nearby.",
                    },
                    dedupe_key=f"alt_ngo:{listing.id}:{alt.ngo_org_id}",
                )
                notified += sent_alt

            sent_donor = await notify_org_members_idempotent(
                self.session,
                org_id=donor_org.id,
                notif_type="urgent_unclaimed_listing",
                payload={
                    "listing_id": str(listing.id),
                    "ticket_code": listing.ticket_code,
                    "alternate_ngo_count": len(alternates),
                    "alternate_ngo_names": [a.display_name for a in alternates],
                },
                dedupe_key=f"urgent_listing:{listing.id}",
            )
            notified += sent_donor

        # 3. Stalled deliveries waiting for volunteer acceptance
        deliv_cutoff = now - timedelta(minutes=policy["stalled_delivery_minutes"])
        stalled_delivs = (
            await self.session.execute(
                select(Delivery, Allocation, FoodListing)
                .join(Allocation, Allocation.id == Delivery.allocation_id)
                .join(FoodListing, FoodListing.id == Allocation.listing_id)
                .where(
                    Delivery.status == "assigned",
                    Delivery.assigned_at.is_not(None),
                    Delivery.assigned_at <= deliv_cutoff,
                    FoodListing.lifecycle_status == "published",
                )
            )
        ).all()
        for delivery, alloc, listing in stalled_delivs:
            sent_ngo = await notify_org_members_idempotent(
                self.session,
                org_id=alloc.ngo_org_id,
                notif_type="stalled_delivery_escalation",
                payload={
                    "delivery_id": str(delivery.id),
                    "ticket_code": listing.ticket_code,
                    "message": (
                        f"Assigned volunteer has not yet accepted delivery for "
                        f"{listing.ticket_code}; consider reassigning."
                    ),
                },
                dedupe_key=f"stalled_deliv_ngo:{delivery.id}",
            )
            notified += sent_ngo
            if delivery.volunteer_id is not None:
                if await notify_user_idempotent(
                    self.session,
                    user_id=delivery.volunteer_id,
                    notif_type="stalled_delivery_reminder",
                    payload={
                        "delivery_id": str(delivery.id),
                        "ticket_code": listing.ticket_code,
                        "message": f"Please accept or decline pickup for {listing.ticket_code}.",
                    },
                    dedupe_key=f"stalled_deliv_vol:{delivery.id}",
                ):
                    notified += 1

        return notified

    async def send_pickup_reminders(self) -> int:
        """Send dedupe-keyed pickup reminders for confirmed allocations nearing window end."""
        policy = await self.get_policy()
        now = datetime.now(UTC)
        cutoff = now + timedelta(minutes=policy["reminder_window_minutes"])
        rows = (
            await self.session.execute(
                select(Allocation, FoodListing)
                .join(FoodListing, FoodListing.id == Allocation.listing_id)
                .where(
                    Allocation.status == "confirmed",
                    FoodListing.lifecycle_status == "published",
                    FoodListing.pickup_end_at > now,
                    FoodListing.pickup_end_at <= cutoff,
                )
            )
        ).all()
        sent = 0
        for alloc, listing in rows:
            sent += await notify_org_members_idempotent(
                self.session,
                org_id=alloc.ngo_org_id,
                notif_type="pickup_window_reminder",
                payload={
                    "allocation_id": str(alloc.id),
                    "listing_id": str(listing.id),
                    "ticket_code": listing.ticket_code,
                    "pickup_end_at": listing.pickup_end_at.isoformat(),
                },
                dedupe_key=f"pickup_rem:{alloc.id}",
            )
        return sent
