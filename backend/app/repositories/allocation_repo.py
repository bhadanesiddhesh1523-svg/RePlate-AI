import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allocation import Allocation, DonationRequest
from app.models.listing import FoodListing
from app.models.operations import IdempotencyKey
from app.models.organization import NgoPreference, Organization, OrganizationMember


class AllocationRepository:
    """Data-access layer for requests, atomic allocations, and idempotency keys."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_idempotency_key(
        self, *, user_id: uuid.UUID, endpoint: str, key: str
    ) -> IdempotencyKey | None:
        stmt = select(IdempotencyKey).where(
            IdempotencyKey.user_id == user_id,
            IdempotencyKey.endpoint == endpoint,
            IdempotencyKey.key == key,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def save_idempotency_key(
        self,
        *,
        user_id: uuid.UUID,
        endpoint: str,
        key: str,
        request_hash: str,
        response_status: int,
        response_body: dict[str, Any],
        expires_at: datetime,
    ) -> IdempotencyKey:
        record = IdempotencyKey(
            user_id=user_id,
            endpoint=endpoint,
            key=key,
            request_hash=request_hash,
            response_status=response_status,
            response_body=response_body,
            expires_at=expires_at,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def get_request(self, request_id: uuid.UUID) -> DonationRequest | None:
        return await self.session.get(DonationRequest, request_id)

    async def get_allocation(self, allocation_id: uuid.UUID) -> Allocation | None:
        return await self.session.get(Allocation, allocation_id)

    async def get_listing_for_update(self, listing_id: uuid.UUID) -> FoodListing | None:
        stmt = (
            select(FoodListing)
            .where(FoodListing.id == listing_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_request_for_update(self, request_id: uuid.UUID) -> DonationRequest | None:
        stmt = (
            select(DonationRequest)
            .where(DonationRequest.id == request_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_allocation_for_update(self, allocation_id: uuid.UUID) -> Allocation | None:
        stmt = (
            select(Allocation)
            .where(Allocation.id == allocation_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_org(self, org_id: uuid.UUID) -> Organization | None:
        return await self.session.get(Organization, org_id)

    async def get_ngo_preference(self, org_id: uuid.UUID) -> NgoPreference | None:
        return await self.session.get(NgoPreference, org_id)

    async def is_active_member(self, org_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        stmt = select(OrganizationMember.id).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user_id,
            OrganizationMember.active.is_(True),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none() is not None

    async def list_requests_for_user(
        self,
        user_id: uuid.UUID,
        *,
        is_admin: bool = False,
        listing_id: uuid.UUID | None = None,
        limit: int = 100,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[DonationRequest]:
        stmt = (
            select(DonationRequest)
            .order_by(DonationRequest.created_at.desc(), DonationRequest.id.desc())
            .limit(min(limit, 100))
        )
        if listing_id is not None:
            stmt = stmt.where(DonationRequest.listing_id == listing_id)
        if cursor is not None:
            cursor_ts, cursor_id = cursor
            stmt = stmt.where(
                or_(
                    DonationRequest.created_at < cursor_ts,
                    and_(
                        DonationRequest.created_at == cursor_ts,
                        DonationRequest.id < cursor_id,
                    ),
                )
            )
        if not is_admin:
            org_ids_stmt = select(OrganizationMember.organization_id).where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.active.is_(True),
            )
            org_ids = list((await self.session.execute(org_ids_stmt)).scalars().all())
            if not org_ids:
                return []
            stmt = stmt.join(FoodListing, FoodListing.id == DonationRequest.listing_id).where(
                (DonationRequest.ngo_org_id.in_(org_ids))
                | (FoodListing.donor_org_id.in_(org_ids))
            )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_allocations_for_user(
        self,
        user_id: uuid.UUID,
        *,
        is_admin: bool = False,
        listing_id: uuid.UUID | None = None,
        limit: int = 100,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[Allocation]:
        stmt = (
            select(Allocation)
            .order_by(Allocation.reserved_at.desc(), Allocation.id.desc())
            .limit(min(limit, 100))
        )
        if listing_id is not None:
            stmt = stmt.where(Allocation.listing_id == listing_id)
        if cursor is not None:
            cursor_ts, cursor_id = cursor
            stmt = stmt.where(
                or_(
                    Allocation.reserved_at < cursor_ts,
                    and_(
                        Allocation.reserved_at == cursor_ts,
                        Allocation.id < cursor_id,
                    ),
                )
            )
        if not is_admin:
            org_ids_stmt = select(OrganizationMember.organization_id).where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.active.is_(True),
            )
            org_ids = list((await self.session.execute(org_ids_stmt)).scalars().all())
            if not org_ids:
                return []
            stmt = stmt.join(FoodListing, FoodListing.id == Allocation.listing_id).where(
                (Allocation.ngo_org_id.in_(org_ids))
                | (FoodListing.donor_org_id.in_(org_ids))
            )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_expired_reserved_candidates(
        self, now: datetime | None = None
    ) -> list[tuple[uuid.UUID, uuid.UUID]]:
        ts = now or datetime.now(UTC)
        stmt = select(Allocation.id, Allocation.listing_id).where(
            Allocation.status == "reserved",
            Allocation.reservation_expires_at <= ts,
        )
        return [(row[0], row[1]) for row in (await self.session.execute(stmt)).all()]
