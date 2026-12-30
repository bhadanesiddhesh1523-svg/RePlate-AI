import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.allocation import Allocation, DonationRequest
from app.models.delivery import Delivery
from app.models.identity import User
from app.models.listing import FoodListing
from app.models.operations import Incident
from app.models.organization import OrganizationMember
from app.policies.escalation import (
    can_transition_incident_status,
    is_listing_reopenable,
)
from app.policies.listings import can_transition_listing_status
from app.repositories.audit_repo import AuditRepository
from app.repositories.donation_repo import DonationRepository
from app.schemas.phase9 import (
    IncidentCreateRequest,
    IncidentResolveRequest,
    IncidentResponse,
)


def _to_incident_response(inc: Incident) -> IncidentResponse:
    return IncidentResponse(
        id=inc.id,
        listing_id=inc.listing_id,
        delivery_id=inc.delivery_id,
        reporter_id=inc.reporter_id,
        category=inc.category,
        description=inc.description,
        status=inc.status,
        resolved_by=inc.resolved_by,
        resolved_at=inc.resolved_at,
        resolution_note=inc.resolution_note,
        created_at=inc.created_at,
    )


class IncidentService:
    """Participant safety reporting and admin incident resolution."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.donation_repo = DonationRepository(session)
        self.audit = AuditRepository(session)

    async def _is_listing_participant(self, user: User, listing: FoodListing) -> bool:
        if user.is_platform_admin:
            return True
        org_ids = set(
            (
                await self.session.execute(
                    select(OrganizationMember.organization_id).where(
                        OrganizationMember.user_id == user.id,
                        OrganizationMember.active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        if listing.donor_org_id in org_ids:
            return True
        if org_ids:
            has_req = (
                await self.session.execute(
                    select(DonationRequest.id)
                    .where(
                        DonationRequest.listing_id == listing.id,
                        DonationRequest.ngo_org_id.in_(org_ids),
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            if has_req is not None:
                return True
            has_alloc = (
                await self.session.execute(
                    select(Allocation.id)
                    .where(
                        Allocation.listing_id == listing.id,
                        Allocation.ngo_org_id.in_(org_ids),
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
            if has_alloc is not None:
                return True
        has_delivery = (
            await self.session.execute(
                select(Delivery.id)
                .join(Allocation, Allocation.id == Delivery.allocation_id)
                .where(
                    Allocation.listing_id == listing.id,
                    Delivery.volunteer_id == user.id,
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        return has_delivery is not None

    async def report_incident(
        self, user: User, payload: IncidentCreateRequest
    ) -> IncidentResponse:
        if (
            payload.listing_id is None
            and payload.delivery_id is None
            and not user.is_platform_admin
        ):
            raise AppError(
                code="INCIDENT_TARGET_REQUIRED",
                message="Specify a listing or delivery to report a concern.",
                status_code=422,
            )

        listing: FoodListing | None = None
        delivery: Delivery | None = None
        if payload.delivery_id is not None:
            delivery = await self.session.get(Delivery, payload.delivery_id)
            if delivery is None:
                raise AppError(
                    code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404
                )
            alloc = await self.session.get(Allocation, delivery.allocation_id)
            if alloc is None:
                raise AppError(
                    code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
                )
            if payload.listing_id is not None and payload.listing_id != alloc.listing_id:
                raise AppError(
                    code="INCIDENT_TARGET_MISMATCH",
                    message="Delivery does not belong to the specified listing.",
                    status_code=422,
                )
            listing = await self.donation_repo.get_listing_for_update(alloc.listing_id)
            if listing is None:
                raise AppError(
                    code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404
                )
        elif payload.listing_id is not None:
            listing = await self.donation_repo.get_listing_for_update(payload.listing_id)
            if listing is None:
                raise AppError(
                    code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404
                )

        if listing is not None and not await self._is_listing_participant(user, listing):
            raise AppError(
                code="FORBIDDEN",
                message="Only participants of this listing or delivery may report an incident.",
                status_code=403,
            )

        inc = Incident(
            listing_id=listing.id if listing is not None else None,
            delivery_id=delivery.id if delivery is not None else None,
            reporter_id=user.id,
            category=payload.category,
            description=payload.description.strip(),
            status="open",
        )
        self.session.add(inc)
        await self.session.flush()

        # Freeze published listing under incident_review; never reopen terminal listings
        if listing is not None and listing.lifecycle_status == "published":
            listing.lifecycle_status = "incident_review"
            await self.donation_repo.record_status_history(
                listing_id=listing.id,
                from_status="published",
                to_status="incident_review",
                actor_id=user.id,
                reason=f"incident:{inc.category}",
            )

        await self.audit.record(
            actor_id=user.id,
            entity_type="incident",
            entity_id=inc.id,
            action="incident_reported",
            after={
                "category": inc.category,
                "listing_id": str(inc.listing_id) if inc.listing_id else None,
                "delivery_id": str(inc.delivery_id) if inc.delivery_id else None,
            },
        )
        await self.session.commit()
        await self.session.refresh(inc)
        return _to_incident_response(inc)

    async def list_incidents(self, limit: int = 50) -> list[IncidentResponse]:
        stmt = select(Incident).order_by(Incident.created_at.desc()).limit(min(limit, 100))
        rows = list((await self.session.execute(stmt)).scalars().all())
        return [_to_incident_response(inc) for inc in rows]

    async def resolve_incident(
        self,
        *,
        incident_id: uuid.UUID,
        admin_user: User,
        payload: IncidentResolveRequest,
    ) -> IncidentResponse:
        inc = await self.session.get(Incident, incident_id)
        if inc is None:
            raise AppError(
                code="INCIDENT_NOT_FOUND", message="Incident not found.", status_code=404
            )
        if not can_transition_incident_status(inc.status, payload.status):
            raise AppError(
                code="INVALID_INCIDENT_TRANSITION",
                message=f"Cannot transition incident from '{inc.status}' to '{payload.status}'.",
                status_code=409,
            )

        now = datetime.now(UTC)
        before_status = inc.status
        inc.status = payload.status
        inc.resolution_note = payload.resolution_note.strip()
        if payload.status in ("resolved", "dismissed"):
            inc.resolved_by = admin_user.id
            inc.resolved_at = now

        if inc.listing_id is not None and payload.listing_action != "none":
            listing = await self.donation_repo.get_listing_for_update(inc.listing_id)
            if listing is not None:
                if not is_listing_reopenable(listing.lifecycle_status):
                    raise AppError(
                        code="LISTING_TERMINAL",
                        message="Closed, cancelled, or expired listings cannot be reopened.",
                        status_code=409,
                    )
                target = (
                    "published"
                    if payload.listing_action == "resume_published"
                    else "closed"
                    if payload.listing_action == "close"
                    else "cancelled"
                )
                if not can_transition_listing_status(listing.lifecycle_status, target):
                    raise AppError(
                        code="INVALID_LISTING_TRANSITION",
                        message=(
                            f"Cannot move listing from '{listing.lifecycle_status}' "
                            f"to '{target}'."
                        ),
                        status_code=409,
                    )
                if target == "published" and now >= listing.pickup_end_at:
                    raise AppError(
                        code="PICKUP_WINDOW_ENDED",
                        message="Cannot resume listing after pickup_end_at has passed.",
                        status_code=409,
                    )
                prev_listing = listing.lifecycle_status
                listing.lifecycle_status = target
                if target in ("closed", "cancelled"):
                    listing.closed_at = now
                await self.donation_repo.record_status_history(
                    listing_id=listing.id,
                    from_status=prev_listing,
                    to_status=target,
                    actor_id=admin_user.id,
                    reason=payload.resolution_note.strip(),
                )

        await self.audit.record(
            actor_id=admin_user.id,
            entity_type="incident",
            entity_id=inc.id,
            action=f"incident_{payload.status}",
            before={"status": before_status},
            after={
                "status": payload.status,
                "listing_action": payload.listing_action,
                "note": inc.resolution_note,
            },
        )
        await self.session.commit()
        await self.session.refresh(inc)
        return _to_incident_response(inc)
