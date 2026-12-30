import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.allocation import Allocation, DonationRequest
from app.models.identity import User
from app.policies.allocation import (
    can_transition_allocation,
    can_transition_request,
    compute_grant_quantity,
)
from app.policies.listings import is_diet_compatible, is_listing_requestable
from app.repositories.allocation_repo import AllocationRepository
from app.repositories.audit_repo import AuditRepository
from app.schemas.allocation import (
    AllocationResponse,
    DonationRequestAccept,
    DonationRequestCreate,
    DonationRequestResponse,
)


def _hash_payload(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def _to_request_response(req: DonationRequest) -> DonationRequestResponse:
    return DonationRequestResponse(
        id=req.id,
        listing_id=req.listing_id,
        ngo_org_id=req.ngo_org_id,
        requested_by=req.requested_by,
        requested_quantity=Decimal(str(req.requested_quantity)),
        status=req.status,
        message=req.message,
        decided_at=req.decided_at,
        created_at=req.created_at,
    )


def _to_allocation_response(alloc: Allocation, now: datetime) -> AllocationResponse:
    return AllocationResponse(
        id=alloc.id,
        listing_id=alloc.listing_id,
        ngo_org_id=alloc.ngo_org_id,
        request_id=alloc.request_id,
        quantity=Decimal(str(alloc.quantity)),
        status=alloc.status,
        reservation_expires_at=alloc.reservation_expires_at,
        reserved_at=alloc.reserved_at,
        confirmed_at=alloc.confirmed_at,
        released_at=alloc.released_at,
        release_reason=alloc.release_reason,
        server_time=now,
    )


class AllocationService:
    """Requests, atomic allocation (FOR UPDATE + Idempotency-Key), release, and expiry."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AllocationRepository(session)
        self.audit = AuditRepository(session)

    async def _check_idempotency(
        self,
        *,
        user_id: uuid.UUID,
        endpoint: str,
        idempotency_key: str,
        request_hash: str,
    ) -> dict[str, Any] | None:
        existing = await self.repo.get_idempotency_key(
            user_id=user_id, endpoint=endpoint, key=idempotency_key
        )
        if existing is None:
            return None
        if existing.request_hash != request_hash:
            raise AppError(
                code="IDEMPOTENCY_CONFLICT",
                message="Idempotency-Key was already used with different request parameters.",
                status_code=409,
            )
        return existing.response_body

    async def create_request(
        self,
        *,
        listing_id: uuid.UUID,
        user: User,
        payload: DonationRequestCreate,
        idempotency_key: str,
    ) -> DonationRequestResponse:
        endpoint = f"POST:/api/v1/donations/{listing_id}/requests"
        req_hash = _hash_payload(payload.model_dump())
        replay = await self._check_idempotency(
            user_id=user.id,
            endpoint=endpoint,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
        )
        if replay is not None:
            return DonationRequestResponse.model_validate(replay)

        ngo = await self.repo.get_org(payload.ngo_org_id)
        if ngo is None or ngo.type != "ngo":
            raise AppError(
                code="NGO_ORG_NOT_FOUND",
                message="NGO organization not found.",
                status_code=404,
            )
        if ngo.verification_status != "approved":
            raise AppError(
                code="ORG_NOT_APPROVED",
                message="Unverified NGOs cannot request surplus food.",
                status_code=403,
            )
        if not user.is_platform_admin and not await self.repo.is_active_member(ngo.id, user.id):
            raise AppError(
                code="FORBIDDEN_ORG_MEMBERSHIP",
                message="Active NGO membership required.",
                status_code=403,
            )

        listing = await self.repo.get_listing_for_update(listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)

        donor_org = await self.repo.get_org(listing.donor_org_id)
        if donor_org is None or donor_org.verification_status != "approved":
            raise AppError(
                code="LISTING_NOT_REQUESTABLE",
                message="Donor organization is not currently approved.",
                status_code=409,
            )

        now = datetime.now(UTC)
        if not is_listing_requestable(
            lifecycle_status=listing.lifecycle_status,
            pickup_end_at=listing.pickup_end_at,
            quantity_available=Decimal(str(listing.quantity_available)),
            now=now,
        ):
            raise AppError(
                code="LISTING_NOT_REQUESTABLE",
                message="Listing is closed, expired, or has no remaining quantity.",
                status_code=409,
            )

        ngo_pref = await self.repo.get_ngo_preference(ngo.id)
        if ngo_pref is not None and not is_diet_compatible(
            listing.diet_type, ngo_pref.accepted_diets
        ):
            raise AppError(
                code="DIET_INCOMPATIBLE",
                message="Listing diet type does not match your NGO accepted diets.",
                status_code=422,
            )

        req = DonationRequest(
            listing_id=listing.id,
            ngo_org_id=ngo.id,
            requested_by=user.id,
            requested_quantity=float(payload.requested_quantity),
            status="pending",
            message=payload.message.strip() if payload.message else None,
        )
        self.session.add(req)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            await self.session.rollback()
            raise AppError(
                code="PENDING_REQUEST_EXISTS",
                message="Your organization already has a pending request for this listing.",
                status_code=409,
            ) from exc

        resp = _to_request_response(req)
        await self.audit.record(
            actor_id=user.id,
            entity_type="donation_request",
            entity_id=req.id,
            action="request_created",
            after={
                "listing_id": str(listing.id),
                "requested_quantity": str(payload.requested_quantity),
            },
        )
        await self.repo.save_idempotency_key(
            user_id=user.id,
            endpoint=endpoint,
            key=idempotency_key,
            request_hash=req_hash,
            response_status=201,
            response_body=resp.model_dump(mode="json"),
            expires_at=now + timedelta(hours=24),
        )
        await self.session.commit()
        return resp

    async def accept_request(
        self,
        *,
        request_id: uuid.UUID,
        user: User,
        payload: DonationRequestAccept | None,
        idempotency_key: str,
    ) -> AllocationResponse:
        """Atomic allocation per docs/ARCHITECTURE.md §6 (order: listing -> request)."""
        endpoint = f"POST:/api/v1/requests/{request_id}/accept"
        req_hash = _hash_payload(payload.model_dump() if payload else {})
        replay = await self._check_idempotency(
            user_id=user.id,
            endpoint=endpoint,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
        )
        if replay is not None:
            return AllocationResponse.model_validate(replay)

        req_lookup = await self.repo.get_request(request_id)
        if req_lookup is None:
            raise AppError(code="REQUEST_NOT_FOUND", message="Request not found.", status_code=404)

        listing = await self.repo.get_listing_for_update(req_lookup.listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)

        req = await self.repo.get_request_for_update(request_id)
        if req is None:
            raise AppError(code="REQUEST_NOT_FOUND", message="Request not found.", status_code=404)

        donor_org = await self.repo.get_org(listing.donor_org_id)
        ngo_org = await self.repo.get_org(req.ngo_org_id)
        if donor_org is None or donor_org.verification_status != "approved":
            raise AppError(
                code="DONOR_NOT_APPROVED",
                message="Donor org is not approved.",
                status_code=403,
            )
        if ngo_org is None or ngo_org.verification_status != "approved":
            raise AppError(
                code="NGO_NOT_APPROVED",
                message="NGO org is not approved.",
                status_code=403,
            )

        if not user.is_platform_admin and not await self.repo.is_active_member(
            donor_org.id, user.id
        ):
            raise AppError(
                code="FORBIDDEN_ORG_MEMBERSHIP",
                message="Only donor organization staff or admin can accept requests.",
                status_code=403,
            )

        now = datetime.now(UTC)
        if listing.lifecycle_status != "published" or now >= listing.pickup_end_at:
            raise AppError(
                code="LISTING_NOT_REQUESTABLE",
                message="Listing is no longer open for allocation.",
                status_code=409,
            )
        if req.status != "pending":
            raise AppError(
                code="REQUEST_NOT_PENDING",
                message=f"Request is already '{req.status}'.",
                status_code=409,
            )

        requested_qty = Decimal(str(req.requested_quantity))
        if (
            payload is not None
            and payload.allocated_quantity is not None
            and payload.allocated_quantity > requested_qty
        ):
            raise AppError(
                code="INVALID_ALLOCATION_QUANTITY",
                message="Allocated quantity cannot exceed the requested quantity.",
                status_code=422,
            )

        avail = Decimal(str(listing.quantity_available))
        grant = compute_grant_quantity(
            requested_quantity=requested_qty,
            quantity_available=avail,
            override_quantity=payload.allocated_quantity if payload else None,
        )
        if grant <= Decimal("0"):
            raise AppError(
                code="LISTING_EXHAUSTED",
                message="No remaining quantity available on this listing.",
                status_code=409,
            )

        settings = get_settings()
        ttl_end = now + timedelta(minutes=settings.RESERVATION_TTL_MINUTES)
        reservation_expires_at = min(ttl_end, listing.pickup_end_at)

        alloc = Allocation(
            listing_id=listing.id,
            ngo_org_id=req.ngo_org_id,
            request_id=req.id,
            quantity=float(grant),
            status="reserved",
            reservation_expires_at=reservation_expires_at,
            reserved_at=now,
        )
        self.session.add(alloc)
        listing.quantity_available = float(avail - grant)
        listing.row_version += 1
        req.status = "accepted"
        req.decided_by = user.id
        req.decided_at = now
        await self.session.flush()

        resp = _to_allocation_response(alloc, now)
        await self.audit.record(
            actor_id=user.id,
            entity_type="allocation",
            entity_id=alloc.id,
            action="allocated",
            before={"quantity_available": str(avail)},
            after={"quantity_available": str(avail - grant), "granted": str(grant)},
        )
        await self.repo.save_idempotency_key(
            user_id=user.id,
            endpoint=endpoint,
            key=idempotency_key,
            request_hash=req_hash,
            response_status=201,
            response_body=resp.model_dump(mode="json"),
            expires_at=now + timedelta(hours=24),
        )
        await self.session.commit()
        return resp

    async def decline_or_cancel_request(
        self,
        *,
        request_id: uuid.UUID,
        user: User,
        target_status: str,
        reason: str | None = None,
    ) -> DonationRequestResponse:
        req_lookup = await self.repo.get_request(request_id)
        if req_lookup is None:
            raise AppError(code="REQUEST_NOT_FOUND", message="Request not found.", status_code=404)
        listing = await self.repo.get_listing_for_update(req_lookup.listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        req = await self.repo.get_request_for_update(request_id)
        if req is None:
            raise AppError(code="REQUEST_NOT_FOUND", message="Request not found.", status_code=404)

        if target_status == "cancelled":
            if not user.is_platform_admin and not await self.repo.is_active_member(
                req.ngo_org_id, user.id
            ):
                raise AppError(
                    code="FORBIDDEN", message="Only requesting NGO can cancel.", status_code=403
                )
        else:
            if not user.is_platform_admin and not await self.repo.is_active_member(
                listing.donor_org_id, user.id
            ):
                raise AppError(
                    code="FORBIDDEN",
                    message="Only donor staff or admin can decline.",
                    status_code=403,
                )

        if not can_transition_request(req.status, target_status):
            raise AppError(
                code="INVALID_REQUEST_TRANSITION",
                message=f"Cannot transition request from '{req.status}' to '{target_status}'.",
                status_code=409,
            )

        now = datetime.now(UTC)
        req.status = target_status
        req.decided_by = user.id
        req.decided_at = now
        await self.audit.record(
            actor_id=user.id,
            entity_type="donation_request",
            entity_id=req.id,
            action=f"request_{target_status}",
            after={"reason": reason},
        )
        await self.session.commit()
        return _to_request_response(req)

    async def confirm_allocation(
        self,
        *,
        allocation_id: uuid.UUID,
        user: User,
        idempotency_key: str,
    ) -> AllocationResponse:
        endpoint = f"POST:/api/v1/allocations/{allocation_id}/confirm"
        req_hash = _hash_payload({"allocation_id": str(allocation_id)})
        replay = await self._check_idempotency(
            user_id=user.id,
            endpoint=endpoint,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
        )
        if replay is not None:
            return AllocationResponse.model_validate(replay)

        alloc = await self.repo.get_allocation_for_update(allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        if not user.is_platform_admin and not await self.repo.is_active_member(
            alloc.ngo_org_id, user.id
        ):
            raise AppError(
                code="FORBIDDEN",
                message="Only the receiving NGO can confirm.",
                status_code=403,
            )

        now = datetime.now(UTC)
        if not can_transition_allocation(alloc.status, "confirmed"):
            raise AppError(
                code="INVALID_ALLOCATION_TRANSITION",
                message=f"Cannot confirm allocation in '{alloc.status}' status.",
                status_code=409,
            )
        if alloc.reservation_expires_at <= now:
            raise AppError(
                code="RESERVATION_EXPIRED",
                message="Reservation expired before confirmation.",
                status_code=409,
            )

        alloc.status = "confirmed"
        alloc.confirmed_at = now
        resp = _to_allocation_response(alloc, now)
        await self.audit.record(
            actor_id=user.id,
            entity_type="allocation",
            entity_id=alloc.id,
            action="confirmed",
            before={"status": "reserved"},
            after={"status": "confirmed"},
        )
        await self.repo.save_idempotency_key(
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

    async def release_allocation(
        self,
        *,
        allocation_id: uuid.UUID,
        user: User,
        reason: str,
        idempotency_key: str,
    ) -> AllocationResponse:
        endpoint = f"POST:/api/v1/allocations/{allocation_id}/release"
        req_hash = _hash_payload({"reason": reason})
        replay = await self._check_idempotency(
            user_id=user.id,
            endpoint=endpoint,
            idempotency_key=idempotency_key,
            request_hash=req_hash,
        )
        if replay is not None:
            return AllocationResponse.model_validate(replay)

        alloc_lookup = await self.repo.get_allocation(allocation_id)
        if alloc_lookup is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        listing = await self.repo.get_listing_for_update(alloc_lookup.listing_id)
        if listing is None:
            raise AppError(code="LISTING_NOT_FOUND", message="Listing not found.", status_code=404)
        alloc = await self.repo.get_allocation_for_update(allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )

        is_party = (
            user.is_platform_admin
            or await self.repo.is_active_member(alloc.ngo_org_id, user.id)
            or await self.repo.is_active_member(listing.donor_org_id, user.id)
        )
        if not is_party:
            raise AppError(
                code="FORBIDDEN",
                message="Not authorized to release allocation.",
                status_code=403,
            )

        if not can_transition_allocation(alloc.status, "released"):
            raise AppError(
                code="INVALID_ALLOCATION_TRANSITION",
                message=f"Cannot release allocation in '{alloc.status}' status.",
                status_code=409,
            )

        from sqlalchemy import select as sa_select

        from app.models.delivery import Delivery, DeliveryEvent

        now = datetime.now(UTC)
        active_delivery = (
            await self.session.execute(
                sa_select(Delivery)
                .where(
                    Delivery.allocation_id == alloc.id,
                    Delivery.status.not_in(("cancelled", "failed", "completed")),
                )
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if active_delivery is not None:
            if active_delivery.status in ("pickup_verified", "in_transit"):
                raise AppError(
                    code="DELIVERY_IN_PROGRESS",
                    message=(
                        "Cannot release allocation after pickup has been verified. "
                        "Resolve the active delivery first."
                    ),
                    status_code=409,
                )
            prev_deliv_status = active_delivery.status
            active_delivery.status = "cancelled"
            self.session.add(
                DeliveryEvent(
                    delivery_id=active_delivery.id,
                    event_type="cancelled",
                    actor_id=user.id,
                    note=f"allocation_released:{reason.strip()}",
                )
            )
            await self.audit.record(
                actor_id=user.id,
                entity_type="delivery",
                entity_id=active_delivery.id,
                action="delivery_cancelled",
                before={"status": prev_deliv_status},
                after={"status": "cancelled", "reason": "allocation_released"},
            )

        before_status = alloc.status
        alloc.status = "released"
        alloc.released_at = now
        alloc.release_reason = reason.strip()

        avail = Decimal(str(listing.quantity_available))
        restored = avail + Decimal(str(alloc.quantity))
        listing.quantity_available = float(restored)
        listing.row_version += 1

        resp = _to_allocation_response(alloc, now)
        await self.audit.record(
            actor_id=user.id,
            entity_type="allocation",
            entity_id=alloc.id,
            action="released",
            before={"status": before_status, "quantity_available": str(avail)},
            after={"status": "released", "quantity_available": str(restored), "reason": reason},
        )
        await self.repo.save_idempotency_key(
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

    async def distribute_allocation(
        self,
        *,
        allocation_id: uuid.UUID,
        user: User,
    ) -> AllocationResponse:
        alloc = await self.repo.get_allocation_for_update(allocation_id)
        if alloc is None:
            raise AppError(
                code="ALLOCATION_NOT_FOUND", message="Allocation not found.", status_code=404
            )
        if not user.is_platform_admin and not await self.repo.is_active_member(
            alloc.ngo_org_id, user.id
        ):
            raise AppError(
                code="FORBIDDEN",
                message="Only the receiving NGO can confirm distribution.",
                status_code=403,
            )
        if not can_transition_allocation(alloc.status, "distributed"):
            raise AppError(
                code="INVALID_ALLOCATION_TRANSITION",
                message=f"Cannot mark allocation distributed from '{alloc.status}'.",
                status_code=409,
            )
        now = datetime.now(UTC)
        alloc.status = "distributed"
        alloc.distributed_at = now
        await self.audit.record(
            actor_id=user.id,
            entity_type="allocation",
            entity_id=alloc.id,
            action="distributed",
            before={"status": "collected"},
            after={"status": "distributed"},
        )
        await self.session.commit()
        return _to_allocation_response(alloc, now)

    async def expire_stale_reservations(self, *, commit: bool = True) -> int:
        """Expire unconfirmed reservations and restore quantity (listing -> alloc order)."""
        now = datetime.now(UTC)
        candidates = await self.repo.list_expired_reserved_candidates(now)
        count = 0
        for alloc_id, listing_id in candidates:
            listing = await self.repo.get_listing_for_update(listing_id)
            if listing is None:
                continue
            alloc = await self.repo.get_allocation_for_update(alloc_id)
            if (
                alloc is None
                or alloc.status != "reserved"
                or alloc.reservation_expires_at > now
            ):
                if commit:
                    await self.session.commit()
                continue
            alloc.status = "expired"
            alloc.released_at = now
            alloc.release_reason = "reservation_ttl_expired"
            avail = Decimal(str(listing.quantity_available))
            restored = avail + Decimal(str(alloc.quantity))
            listing.quantity_available = float(restored)
            listing.row_version += 1
            await self.audit.record(
                actor_id=None,
                entity_type="allocation",
                entity_id=alloc.id,
                action="reservation_expired",
                before={"status": "reserved", "quantity_available": str(avail)},
                after={"status": "expired", "quantity_available": str(restored)},
            )
            if commit:
                await self.session.commit()
            count += 1
        return count
