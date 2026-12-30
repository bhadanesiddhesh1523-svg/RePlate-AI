import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.handover import (
    generate_otp_code,
    generate_qr_token,
    hash_qr_token,
    make_otp_hmac,
    verify_otp_hmac,
)
from app.models.delivery import Delivery, DeliveryEvent, HandoverToken
from app.models.identity import User
from app.policies.delivery import (
    HANDOVER_TOKEN_TTL_MINUTES,
    MAX_OTP_ATTEMPTS,
    can_reassign_delivery,
    can_transition_delivery,
)
from app.repositories.allocation_repo import AllocationRepository
from app.repositories.audit_repo import AuditRepository
from app.repositories.delivery_repo import DeliveryRepository
from app.schemas.delivery import (
    AvailableVolunteerResponse,
    DeliveryAssignRequest,
    DeliveryCreateRequest,
    DeliveryEventResponse,
    DeliveryResponse,
    DeliveryVerifyHandoverRequest,
    HandoverStubResponse,
)


def _hash_payload(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


class DeliveryService:
    """Delivery dispatch, volunteer progression, and single-use OTP/QR handover."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = DeliveryRepository(session)
        self.alloc_repo = AllocationRepository(session)
        self.audit = AuditRepository(session)

    async def _build_response(
        self, delivery: Delivery, *, reveal_exact: bool, now: datetime
    ) -> DeliveryResponse:
        alloc = await self.repo.get_allocation(delivery.allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        listing = await self.repo.get_listing(alloc.listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        donor_org = await self.repo.get_org(listing.donor_org_id)
        ngo_org = await self.repo.get_org(alloc.ngo_org_id)
        if donor_org is None or ngo_org is None:
            raise AppError(code="ORG_NOT_FOUND", message="Organization not found.", status_code=404)

        events = await self.repo.list_events(delivery.id)
        return DeliveryResponse(
            id=delivery.id,
            allocation_id=delivery.allocation_id,
            listing_id=listing.id,
            ticket_code=listing.ticket_code,
            listing_title=listing.title,
            collector_type=delivery.collector_type,
            volunteer_id=delivery.volunteer_id,
            status=delivery.status,
            assigned_at=delivery.assigned_at,
            accepted_at=delivery.accepted_at,
            failed_reason=delivery.failed_reason,
            pickup_area_label=f"{donor_org.city}, {donor_org.state}",
            dropoff_area_label=f"{ngo_org.city}, {ngo_org.state}",
            pickup_exact_address=(
                f"{donor_org.address_line}, {donor_org.city}, "
                f"{donor_org.state} {donor_org.postal_code}"
                if reveal_exact
                else None
            ),
            dropoff_exact_address=(
                f"{ngo_org.address_line}, {ngo_org.city}, {ngo_org.state} {ngo_org.postal_code}"
                if reveal_exact
                else None
            ),
            pickup_contact_phone=donor_org.contact_phone if reveal_exact else None,
            dropoff_contact_phone=ngo_org.contact_phone if reveal_exact else None,
            pickup_lat=donor_org.lat if reveal_exact else donor_org.public_lat,
            pickup_lon=donor_org.lon if reveal_exact else donor_org.public_lon,
            dropoff_lat=ngo_org.lat if reveal_exact else ngo_org.public_lat,
            dropoff_lon=ngo_org.lon if reveal_exact else ngo_org.public_lon,
            events=[
                DeliveryEventResponse(
                    id=ev.id,
                    event_type=ev.event_type,
                    actor_id=ev.actor_id,
                    note=ev.note,
                    created_at=ev.created_at,
                )
                for ev in events
            ],
            server_time=now,
            created_at=delivery.created_at,
        )

    async def _require_party_or_volunteer(
        self, delivery: Delivery, user: User
    ) -> tuple[bool, bool, bool]:
        """Return (is_donor, is_ngo, is_assigned_volunteer) or raise 403."""
        alloc = await self.repo.get_allocation(delivery.allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        listing = await self.repo.get_listing(alloc.listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)

        is_donor = await self.repo.is_active_member(listing.donor_org_id, user.id)
        is_ngo = await self.repo.is_active_member(alloc.ngo_org_id, user.id)
        is_volunteer = delivery.volunteer_id == user.id
        if not (user.is_platform_admin or is_donor or is_ngo or is_volunteer):
            raise AppError(
                code="FORBIDDEN",
                message="Not authorized to access this delivery.",
                status_code=403,
            )
        return is_donor, is_ngo, is_volunteer

    async def create_delivery(
        self, user: User, payload: DeliveryCreateRequest
    ) -> DeliveryResponse:
        alloc = await self.repo.get_allocation_for_update(payload.allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        if not user.is_platform_admin and not await self.repo.is_active_member(
            alloc.ngo_org_id, user.id
        ):
            raise AppError(
                code="FORBIDDEN",
                message="Only the receiving NGO or admin can create a delivery.",
                status_code=403,
            )
        if alloc.status != "confirmed":
            raise AppError(
                code="ALLOCATION_NOT_CONFIRMED",
                message="Allocation must be confirmed before creating a delivery.",
                status_code=409,
            )
        if await self.repo.get_active_delivery_for_allocation(alloc.id) is not None:
            raise AppError(
                code="DELIVERY_ALREADY_EXISTS",
                message="An active delivery already exists for this allocation.",
                status_code=409,
            )

        if payload.collector_type == "volunteer":
            if payload.volunteer_id is None:
                raise AppError(
                    code="VOLUNTEER_REQUIRED",
                    message="Select an approved volunteer for volunteer collection.",
                    status_code=422,
                )
            vol = await self.repo.get_volunteer_profile(payload.volunteer_id)
            if vol is None or vol.verification_status != "approved":
                raise AppError(
                    code="VOLUNTEER_NOT_APPROVED",
                    message="Selected volunteer profile is not approved.",
                    status_code=403,
                )

        now = datetime.now(UTC)
        delivery = Delivery(
            allocation_id=alloc.id,
            collector_type=payload.collector_type,
            volunteer_id=payload.volunteer_id if payload.collector_type == "volunteer" else None,
            status="assigned",
            assigned_at=now,
        )
        self.session.add(delivery)
        await self.session.flush()
        self.session.add(
            DeliveryEvent(
                delivery_id=delivery.id,
                event_type="assigned",
                actor_id=user.id,
                note=f"collector_type={payload.collector_type}",
            )
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="delivery",
            entity_id=delivery.id,
            action="delivery_created",
            after={
                "allocation_id": str(alloc.id),
                "collector_type": payload.collector_type,
                "volunteer_id": str(delivery.volunteer_id) if delivery.volunteer_id else None,
            },
        )
        await self.session.commit()
        await self.session.refresh(delivery)
        return await self._build_response(
            delivery, reveal_exact=self._should_reveal_exact(delivery, user), now=now
        )

    def _should_reveal_exact(self, delivery: Delivery, user: User) -> bool:
        """Withhold exact pickup/drop-off addresses from volunteers on cancelled/failed tasks."""
        if user.is_platform_admin:
            return True
        if delivery.status in ("cancelled", "failed"):
            return False
        return True

    async def list_deliveries(
        self, user: User, *, volunteer_only: bool = False
    ) -> list[DeliveryResponse]:
        if volunteer_only and not user.is_platform_admin:
            vol = await self.repo.get_volunteer_profile(user.id)
            if vol is None or vol.verification_status != "approved":
                raise AppError(
                    code="VOLUNTEER_NOT_APPROVED",
                    message="Approved volunteer profile required.",
                    status_code=403,
                )
        rows = await self.repo.list_deliveries_for_user(
            user.id, is_admin=user.is_platform_admin, volunteer_only=volunteer_only
        )
        if not rows:
            return []
        now = datetime.now(UTC)
        # Batch-load related rows to avoid N+1 queries per delivery.
        from sqlalchemy import select

        from app.models.allocation import Allocation
        from app.models.listing import FoodListing
        from app.models.organization import Organization

        alloc_ids = [d.allocation_id for d in rows]
        alloc_map = {
            a.id: a
            for a in (
                await self.session.execute(select(Allocation).where(Allocation.id.in_(alloc_ids)))
            )
            .scalars()
            .all()
        }
        listing_ids = list({a.listing_id for a in alloc_map.values()})
        listing_map = (
            {
                lst.id: lst
                for lst in (
                    await self.session.execute(
                        select(FoodListing).where(FoodListing.id.in_(listing_ids))
                    )
                )
                .scalars()
                .all()
            }
            if listing_ids
            else {}
        )
        org_ids = list(
            {a.ngo_org_id for a in alloc_map.values()}
            | {lst.donor_org_id for lst in listing_map.values()}
        )
        org_map = (
            {
                o.id: o
                for o in (
                    await self.session.execute(
                        select(Organization).where(Organization.id.in_(org_ids))
                    )
                )
                .scalars()
                .all()
            }
            if org_ids
            else {}
        )
        delivery_ids = [d.id for d in rows]
        events_by_delivery: dict[uuid.UUID, list[DeliveryEvent]] = {}
        for ev in (
            await self.session.execute(
                select(DeliveryEvent)
                .where(DeliveryEvent.delivery_id.in_(delivery_ids))
                .order_by(DeliveryEvent.created_at.asc())
            )
        ).scalars().all():
            events_by_delivery.setdefault(ev.delivery_id, []).append(ev)

        responses: list[DeliveryResponse] = []
        for delivery in rows:
            alloc = alloc_map.get(delivery.allocation_id)
            listing = listing_map.get(alloc.listing_id) if alloc else None
            donor_org = org_map.get(listing.donor_org_id) if listing else None
            ngo_org = org_map.get(alloc.ngo_org_id) if alloc else None
            if not (alloc and listing and donor_org and ngo_org):
                continue
            reveal_exact = self._should_reveal_exact(delivery, user)
            events = events_by_delivery.get(delivery.id, [])
            responses.append(
                DeliveryResponse(
                    id=delivery.id,
                    allocation_id=delivery.allocation_id,
                    listing_id=listing.id,
                    ticket_code=listing.ticket_code,
                    listing_title=listing.title,
                    collector_type=delivery.collector_type,
                    volunteer_id=delivery.volunteer_id,
                    status=delivery.status,
                    assigned_at=delivery.assigned_at,
                    accepted_at=delivery.accepted_at,
                    failed_reason=delivery.failed_reason,
                    pickup_area_label=f"{donor_org.city}, {donor_org.state}",
                    dropoff_area_label=f"{ngo_org.city}, {ngo_org.state}",
                    pickup_exact_address=(
                        f"{donor_org.address_line}, {donor_org.city}, "
                        f"{donor_org.state} {donor_org.postal_code}"
                        if reveal_exact
                        else None
                    ),
                    dropoff_exact_address=(
                        f"{ngo_org.address_line}, {ngo_org.city}, "
                        f"{ngo_org.state} {ngo_org.postal_code}"
                        if reveal_exact
                        else None
                    ),
                    pickup_contact_phone=donor_org.contact_phone if reveal_exact else None,
                    dropoff_contact_phone=ngo_org.contact_phone if reveal_exact else None,
                    pickup_lat=donor_org.lat if reveal_exact else donor_org.public_lat,
                    pickup_lon=donor_org.lon if reveal_exact else donor_org.public_lon,
                    dropoff_lat=ngo_org.lat if reveal_exact else ngo_org.public_lat,
                    dropoff_lon=ngo_org.lon if reveal_exact else ngo_org.public_lon,
                    events=[
                        DeliveryEventResponse(
                            id=ev.id,
                            event_type=ev.event_type,
                            actor_id=ev.actor_id,
                            note=ev.note,
                            created_at=ev.created_at,
                        )
                        for ev in events
                    ],
                    server_time=now,
                    created_at=delivery.created_at,
                )
            )
        return responses

    async def get_delivery(self, delivery_id: uuid.UUID, user: User) -> DeliveryResponse:
        delivery = await self.repo.get_delivery(delivery_id)
        if delivery is None:
            raise AppError(
                code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404
            )
        is_donor, is_ngo, _ = await self._require_party_or_volunteer(delivery, user)
        reveal = (
            True
            if (user.is_platform_admin or is_donor or is_ngo)
            else self._should_reveal_exact(delivery, user)
        )
        return await self._build_response(delivery, reveal_exact=reveal, now=datetime.now(UTC))

    async def list_available_volunteers(self, user: User) -> list[AvailableVolunteerResponse]:
        if not user.is_platform_admin:
            from sqlalchemy import select

            from app.models.organization import Organization, OrganizationMember

            ngo_stmt = (
                select(Organization.id)
                .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
                .where(
                    OrganizationMember.user_id == user.id,
                    OrganizationMember.active.is_(True),
                    Organization.type == "ngo",
                    Organization.verification_status == "approved",
                )
                .limit(1)
            )
            if (await self.session.execute(ngo_stmt)).scalar_one_or_none() is None:
                raise AppError(
                    code="FORBIDDEN",
                    message="Approved NGO organization membership required to list volunteers.",
                    status_code=403,
                )
        rows = await self.repo.list_approved_volunteers()
        return [
            AvailableVolunteerResponse(
                user_id=profile.user_id,
                display_name=vol_user.display_name,
                service_radius_km=profile.service_radius_km,
                has_vehicle=profile.has_vehicle,
                coarse_lat=profile.coarse_lat,
                coarse_lon=profile.coarse_lon,
                availability=profile.availability,
            )
            for profile, vol_user in rows
        ]

    async def assign_volunteer(
        self,
        delivery_id: uuid.UUID,
        user: User,
        payload: DeliveryAssignRequest,
        *,
        is_reassign: bool,
    ) -> DeliveryResponse:
        delivery = await self.repo.get_delivery_for_update(delivery_id)
        if delivery is None:
            raise AppError(
                code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404
            )
        alloc = await self.repo.get_allocation(delivery.allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        if not user.is_platform_admin and not await self.repo.is_active_member(
            alloc.ngo_org_id, user.id
        ):
            raise AppError(
                code="FORBIDDEN",
                message="Only NGO staff or admin can assign volunteers.",
                status_code=403,
            )
        if not can_reassign_delivery(delivery.status):
            raise AppError(
                code="INVALID_DELIVERY_TRANSITION",
                message=f"Cannot assign volunteer when delivery is '{delivery.status}'.",
                status_code=409,
            )
        vol = await self.repo.get_volunteer_profile(payload.volunteer_id)
        if vol is None or vol.verification_status != "approved":
            raise AppError(
                code="VOLUNTEER_NOT_APPROVED",
                message="Volunteer profile is not approved.",
                status_code=403,
            )

        now = datetime.now(UTC)
        before_vol = str(delivery.volunteer_id) if delivery.volunteer_id else None
        delivery.collector_type = "volunteer"
        delivery.volunteer_id = payload.volunteer_id
        delivery.status = "assigned"
        delivery.assigned_at = now
        delivery.accepted_at = None

        ev_type = "reassigned" if is_reassign else "assigned"
        self.session.add(
            DeliveryEvent(
                delivery_id=delivery.id,
                event_type=ev_type,
                actor_id=user.id,
                note=payload.reason,
            )
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="delivery",
            entity_id=delivery.id,
            action=f"delivery_{ev_type}",
            before={"volunteer_id": before_vol},
            after={"volunteer_id": str(payload.volunteer_id), "reason": payload.reason},
        )
        await self.session.commit()
        await self.session.refresh(delivery)
        return await self._build_response(
            delivery, reveal_exact=self._should_reveal_exact(delivery, user), now=now
        )

    async def volunteer_progress(
        self,
        delivery_id: uuid.UUID,
        user: User,
        target_status: str,
    ) -> DeliveryResponse:
        delivery = await self.repo.get_delivery_for_update(delivery_id)
        if delivery is None:
            raise AppError(
                code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404
            )
        if delivery.volunteer_id != user.id:
            raise AppError(
                code="FORBIDDEN",
                message="Only the assigned volunteer can progress this delivery.",
                status_code=403,
            )
        vol = await self.repo.get_volunteer_profile(user.id)
        if vol is None or vol.verification_status != "approved":
            raise AppError(
                code="VOLUNTEER_NOT_APPROVED",
                message="Approved volunteer profile required.",
                status_code=403,
            )
        if not can_transition_delivery(delivery.status, target_status):
            raise AppError(
                code="INVALID_DELIVERY_TRANSITION",
                message=(
                    f"Cannot transition delivery from '{delivery.status}' to '{target_status}'."
                ),
                status_code=409,
            )

        now = datetime.now(UTC)
        before = delivery.status
        delivery.status = target_status
        if target_status == "accepted_by_volunteer":
            delivery.accepted_at = now
        self.session.add(
            DeliveryEvent(
                delivery_id=delivery.id,
                event_type=target_status,
                actor_id=user.id,
            )
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="delivery",
            entity_id=delivery.id,
            action=f"delivery_{target_status}",
            before={"status": before},
            after={"status": target_status},
        )
        await self.session.commit()
        await self.session.refresh(delivery)
        return await self._build_response(
            delivery, reveal_exact=self._should_reveal_exact(delivery, user), now=now
        )

    async def issue_handover_stub(
        self,
        delivery_id: uuid.UUID,
        stage: str,
        user: User,
    ) -> HandoverStubResponse:
        if stage not in ("pickup", "dropoff"):
            raise AppError(
                code="INVALID_STAGE",
                message="Stage must be 'pickup' or 'dropoff'.",
                status_code=422,
            )
        delivery = await self.repo.get_delivery_for_update(delivery_id)
        if delivery is None:
            raise AppError(
                code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404
            )
        alloc = await self.repo.get_allocation(delivery.allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        listing = await self.repo.get_listing(alloc.listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)

        if stage == "pickup":
            if not user.is_platform_admin and not await self.repo.is_active_member(
                listing.donor_org_id, user.id
            ):
                raise AppError(
                    code="FORBIDDEN",
                    message="Only donor staff or admin can view the pickup handover stub.",
                    status_code=403,
                )
            if delivery.status not in ("assigned", "accepted_by_volunteer", "pickup_arrived"):
                raise AppError(
                    code="INVALID_DELIVERY_STATE",
                    message=f"Pickup stub cannot be issued in '{delivery.status}' state.",
                    status_code=409,
                )
        else:
            if not user.is_platform_admin and not await self.repo.is_active_member(
                alloc.ngo_org_id, user.id
            ):
                raise AppError(
                    code="FORBIDDEN",
                    message="Only receiving NGO staff or admin can view the drop-off stub.",
                    status_code=403,
                )
            if delivery.status not in ("pickup_verified", "in_transit"):
                raise AppError(
                    code="INVALID_DELIVERY_STATE",
                    message=f"Drop-off stub cannot be issued in '{delivery.status}' state.",
                    status_code=409,
                )

        now = datetime.now(UTC)
        await self.repo.invalidate_active_handover_tokens(delivery.id, stage, now)

        settings = get_settings()
        otp_code = generate_otp_code()
        qr_token = generate_qr_token()
        expires_at = now + timedelta(minutes=HANDOVER_TOKEN_TTL_MINUTES)

        token_row = HandoverToken(
            delivery_id=delivery.id,
            stage=stage,
            otp_hmac=make_otp_hmac(
                otp_code=otp_code,
                delivery_id=delivery.id,
                stage=stage,
                hmac_key=settings.OTP_HMAC_KEY,
            ),
            qr_token_hash=hash_qr_token(qr_token),
            expires_at=expires_at,
            attempts=0,
        )
        self.session.add(token_row)
        await self.audit.record(
            actor_id=user.id,
            entity_type="delivery",
            entity_id=delivery.id,
            action=f"handover_{stage}_issued",
            after={"expires_at": expires_at.isoformat()},
        )
        await self.session.commit()

        counterparty = await self.repo.get_org(
            alloc.ngo_org_id if stage == "pickup" else listing.donor_org_id
        )
        stage_literal: Literal["pickup", "dropoff"] = (
            "pickup" if stage == "pickup" else "dropoff"
        )
        return HandoverStubResponse(
            delivery_id=delivery.id,
            stage=stage_literal,
            ticket_code=listing.ticket_code,
            otp_code=otp_code,
            qr_token=qr_token,
            counterparty_label=counterparty.display_name if counterparty else "Counterparty",
            expires_at=expires_at,
            server_time=now,
        )

    async def verify_handover(
        self,
        *,
        delivery_id: uuid.UUID,
        stage: str,
        user: User,
        payload: DeliveryVerifyHandoverRequest,
        idempotency_key: str,
    ) -> DeliveryResponse:
        endpoint = f"POST:/api/v1/deliveries/{delivery_id}/verify-{stage}"
        req_hash = _hash_payload(
            {
                "stage": stage,
                "has_otp": bool(payload.otp_code),
                "has_qr": bool(payload.qr_token),
            }
        )
        existing = await self.alloc_repo.get_idempotency_key(
            user_id=user.id, endpoint=endpoint, key=idempotency_key
        )
        if existing is not None:
            if existing.request_hash != req_hash:
                raise AppError(
                    code="IDEMPOTENCY_CONFLICT",
                    message="Idempotency-Key already used with different payload.",
                    status_code=409,
                )
            return DeliveryResponse.model_validate(existing.response_body)

        delivery = await self.repo.get_delivery_for_update(delivery_id)
        if delivery is None:
            raise AppError(
                code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404
            )
        alloc = await self.repo.get_allocation_for_update(delivery.allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        listing = await self.repo.get_listing(alloc.listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)

        if not user.is_platform_admin:
            if delivery.collector_type == "volunteer":
                if delivery.volunteer_id != user.id:
                    raise AppError(
                        code="FORBIDDEN",
                        message="Only the assigned volunteer can verify handover.",
                        status_code=403,
                    )
                vol = await self.repo.get_volunteer_profile(user.id)
                if vol is None or vol.verification_status != "approved":
                    raise AppError(
                        code="VOLUNTEER_NOT_APPROVED",
                        message="Approved volunteer profile required.",
                        status_code=403,
                    )
            elif delivery.collector_type == "ngo_staff":
                if not await self.repo.is_active_member(alloc.ngo_org_id, user.id):
                    raise AppError(code="FORBIDDEN", message="NGO staff required.", status_code=403)
            elif not await self.repo.is_active_member(listing.donor_org_id, user.id):
                raise AppError(code="FORBIDDEN", message="Donor staff required.", status_code=403)

        expected_from = "pickup_arrived" if stage == "pickup" else "in_transit"
        if delivery.status != expected_from:
            raise AppError(
                code="INVALID_DELIVERY_TRANSITION",
                message=(
                    f"Delivery must be in '{expected_from}' to verify {stage}, "
                    f"got '{delivery.status}'."
                ),
                status_code=409,
            )

        token = await self.repo.get_active_handover_token_for_update(delivery.id, stage)
        if token is None:
            raise AppError(
                code="HANDOVER_TOKEN_NOT_FOUND",
                message="No active handover token found; ask the holder to issue a stub.",
                status_code=409,
            )

        now = datetime.now(UTC)
        if token.expires_at <= now:
            raise AppError(
                code="HANDOVER_TOKEN_EXPIRED",
                message="Handover token has expired; request a new stub.",
                status_code=409,
            )
        if token.attempts >= MAX_OTP_ATTEMPTS:
            raise AppError(
                code="HANDOVER_ATTEMPTS_EXCEEDED",
                message="Maximum handover verification attempts reached; issue a new stub.",
                status_code=429,
            )

        settings = get_settings()
        otp_ok = (
            verify_otp_hmac(
                otp_code=payload.otp_code,
                stored_otp_hmac=token.otp_hmac,
                delivery_id=delivery.id,
                stage=stage,
                hmac_key=settings.OTP_HMAC_KEY,
            )
            if payload.otp_code
            else False
        )
        qr_ok = (
            hmac.compare_digest(hash_qr_token(payload.qr_token), token.qr_token_hash)
            if payload.qr_token
            else False
        )
        if not (otp_ok or qr_ok):
            token.attempts += 1
            attempts_now = token.attempts
            await self.session.commit()
            if attempts_now >= MAX_OTP_ATTEMPTS:
                raise AppError(
                    code="HANDOVER_ATTEMPTS_EXCEEDED",
                    message="Maximum handover verification attempts reached; issue a new stub.",
                    status_code=429,
                )
            raise AppError(
                code="INVALID_HANDOVER_TOKEN",
                message="Invalid handover OTP or QR token.",
                status_code=422,
            )

        token.used_at = now
        before_status = delivery.status
        if stage == "pickup":
            if alloc.status != "confirmed":
                raise AppError(
                    code="ALLOCATION_NOT_CONFIRMED",
                    message=(
                        f"Cannot verify pickup when allocation status is '{alloc.status}'."
                    ),
                    status_code=409,
                )
            delivery.status = "pickup_verified"
            alloc.status = "collected"
            alloc.collected_at = now
            self.session.add(
                DeliveryEvent(
                    delivery_id=delivery.id,
                    event_type="pickup_verified",
                    actor_id=user.id,
                    lat=payload.lat,
                    lon=payload.lon,
                )
            )
        else:
            delivery.status = "completed"
            self.session.add(
                DeliveryEvent(
                    delivery_id=delivery.id,
                    event_type="dropoff_verified",
                    actor_id=user.id,
                    lat=payload.lat,
                    lon=payload.lon,
                )
            )
            self.session.add(
                DeliveryEvent(
                    delivery_id=delivery.id,
                    event_type="completed",
                    actor_id=user.id,
                )
            )

        await self.audit.record(
            actor_id=user.id,
            entity_type="delivery",
            entity_id=delivery.id,
            action=f"delivery_{stage}_verified",
            before={"status": before_status},
            after={"status": delivery.status},
        )
        await self.session.flush()
        resp = await self._build_response(delivery, reveal_exact=True, now=now)
        await self.alloc_repo.save_idempotency_key(
            user_id=user.id,
            endpoint=endpoint,
            key=idempotency_key,
            request_hash=req_hash,
            response_status=200,
            response_body=resp.model_dump(mode="json"),
            expires_at=now + timedelta(hours=24),
        )
        await self.session.commit()
        return resp

    async def cancel_or_fail_delivery(
        self,
        *,
        delivery_id: uuid.UUID,
        user: User,
        target_status: str,
        reason: str,
    ) -> DeliveryResponse:
        delivery = await self.repo.get_delivery_for_update(delivery_id)
        if delivery is None:
            raise AppError(
                code="DELIVERY_NOT_FOUND", message="Delivery not found.", status_code=404
            )
        is_donor, is_ngo, _ = await self._require_party_or_volunteer(delivery, user)

        if target_status == "cancelled":
            if not (user.is_platform_admin or is_donor or is_ngo):
                raise AppError(
                    code="FORBIDDEN",
                    message="Only donor staff, NGO staff, or admin can cancel a delivery.",
                    status_code=403,
                )
        elif not user.is_platform_admin:
            raise AppError(
                code="FORBIDDEN_ADMIN",
                message="Only platform admin can mark a delivery as failed.",
                status_code=403,
            )

        if not can_transition_delivery(delivery.status, target_status):
            raise AppError(
                code="INVALID_DELIVERY_TRANSITION",
                message=(
                    f"Cannot transition delivery from '{delivery.status}' to '{target_status}'."
                ),
                status_code=409,
            )

        now = datetime.now(UTC)
        before = delivery.status
        delivery.status = target_status
        if target_status == "failed":
            delivery.failed_reason = reason.strip()
        self.session.add(
            DeliveryEvent(
                delivery_id=delivery.id,
                event_type=target_status,
                actor_id=user.id,
                note=reason.strip(),
            )
        )
        await self.audit.record(
            actor_id=user.id,
            entity_type="delivery",
            entity_id=delivery.id,
            action=f"delivery_{target_status}",
            before={"status": before},
            after={"status": target_status, "reason": reason.strip()},
        )
        await self.session.commit()
        await self.session.refresh(delivery)
        return await self._build_response(
            delivery, reveal_exact=self._should_reveal_exact(delivery, user), now=now
        )
