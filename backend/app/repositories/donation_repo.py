import uuid
from datetime import UTC, datetime

from sqlalchemy import Float, and_, cast, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allocation import Allocation, DonationRequest
from app.models.listing import (
    FoodImage,
    FoodListing,
    FoodSafetyRecord,
    ListingStatusHistory,
)
from app.models.organization import Organization, OrganizationMember
from app.policies.location import EARTH_RADIUS_KM


class DonationRepository:
    """Data-access layer for food listings, safety records, and images."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_listing(self, listing_id: uuid.UUID) -> FoodListing | None:
        return await self.session.get(FoodListing, listing_id)

    async def get_listing_for_update(self, listing_id: uuid.UUID) -> FoodListing | None:
        stmt = (
            select(FoodListing)
            .where(FoodListing.id == listing_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_safety_record(self, listing_id: uuid.UUID) -> FoodSafetyRecord | None:
        stmt = select(FoodSafetyRecord).where(FoodSafetyRecord.listing_id == listing_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_org(self, org_id: uuid.UUID) -> Organization | None:
        return await self.session.get(Organization, org_id)

    async def get_active_member(
        self, org_id: uuid.UUID, user_id: uuid.UUID
    ) -> OrganizationMember | None:
        stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user_id,
            OrganizationMember.active.is_(True),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def user_has_any_approved_org(self, user_id: uuid.UUID) -> bool:
        stmt = (
            select(Organization.id)
            .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
            .where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.active.is_(True),
                Organization.verification_status == "approved",
            )
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none() is not None

    async def user_has_accepted_allocation_for_listing(
        self, listing_id: uuid.UUID, user_id: uuid.UUID
    ) -> bool:
        stmt = (
            select(Allocation.id)
            .join(
                OrganizationMember,
                OrganizationMember.organization_id == Allocation.ngo_org_id,
            )
            .where(
                Allocation.listing_id == listing_id,
                OrganizationMember.user_id == user_id,
                OrganizationMember.active.is_(True),
                Allocation.status.in_(("reserved", "confirmed", "collected", "distributed")),
            )
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none() is not None

    async def check_postgis_available(self) -> bool:
        """Check if PostGIS extension is installed in the connected PostgreSQL DB."""
        stmt = text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis')")
        return bool((await self.session.execute(stmt)).scalar_one())

    async def list_donations(
        self,
        *,
        status: str | None = None,
        diet_type: str | None = None,
        category: str | None = None,
        donor_org_id: uuid.UUID | None = None,
        query_text: str | None = None,
        requestable_only: bool = False,
        near_lat: float | None = None,
        near_lon: float | None = None,
        radius_km: float | None = None,
        now: datetime | None = None,
        limit: int = 20,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[tuple[FoodListing, Organization, FoodSafetyRecord | None, float | None]]:
        has_origin = near_lat is not None and near_lon is not None
        if has_origin:
            assert near_lat is not None and near_lon is not None
            lat1 = func.radians(cast(near_lat, Float))
            lon1 = func.radians(cast(near_lon, Float))
            lat2 = func.radians(Organization.public_lat)
            lon2 = func.radians(Organization.public_lon)
            cos_arg = (
                func.sin(lat1) * func.sin(lat2)
                + func.cos(lat1) * func.cos(lat2) * func.cos(lon2 - lon1)
            )
            clamped = func.least(1.0, func.greatest(-1.0, cos_arg))
            distance_expr = (EARTH_RADIUS_KM * func.acos(clamped)).label("distance_km")
            stmt = (
                select(FoodListing, Organization, FoodSafetyRecord, distance_expr)
                .join(Organization, Organization.id == FoodListing.donor_org_id)
                .outerjoin(FoodSafetyRecord, FoodSafetyRecord.listing_id == FoodListing.id)
                .where(
                    Organization.public_lat.is_not(None),
                    Organization.public_lon.is_not(None),
                )
                .order_by(distance_expr.asc(), FoodListing.pickup_end_at.asc())
                .limit(min(limit, 100))
            )
            if radius_km is not None:
                stmt = stmt.where(distance_expr <= radius_km)
        else:
            stmt = (
                select(FoodListing, Organization, FoodSafetyRecord)
                .join(Organization, Organization.id == FoodListing.donor_org_id)
                .outerjoin(FoodSafetyRecord, FoodSafetyRecord.listing_id == FoodListing.id)
                .order_by(FoodListing.pickup_end_at.asc(), FoodListing.id.asc())
                .limit(min(limit, 100))
            )

        if status:
            stmt = stmt.where(FoodListing.lifecycle_status == status)
        if diet_type:
            stmt = stmt.where(func.lower(FoodListing.diet_type) == diet_type.strip().lower())
        if category:
            stmt = stmt.where(func.lower(FoodListing.category) == category.strip().lower())
        if donor_org_id:
            stmt = stmt.where(FoodListing.donor_org_id == donor_org_id)
        if query_text and query_text.strip():
            escaped = (
                query_text.strip()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pattern = f"%{escaped}%"
            stmt = stmt.where(
                or_(
                    FoodListing.title.ilike(pattern, escape="\\"),
                    FoodListing.description.ilike(pattern, escape="\\"),
                    FoodListing.ticket_code.ilike(pattern, escape="\\"),
                    Organization.display_name.ilike(pattern, escape="\\"),
                )
            )
        if requestable_only:
            ts = now or datetime.now(UTC)
            stmt = stmt.where(
                FoodListing.lifecycle_status == "published",
                FoodListing.pickup_end_at > ts,
                FoodListing.quantity_available > 0,
            )
        if cursor is not None and not has_origin:
            cursor_ts, cursor_id = cursor
            stmt = stmt.where(
                or_(
                    FoodListing.pickup_end_at > cursor_ts,
                    and_(
                        FoodListing.pickup_end_at == cursor_ts,
                        FoodListing.id > cursor_id,
                    ),
                )
            )
        rows = list((await self.session.execute(stmt)).all())
        if has_origin:
            return [
                (row[0], row[1], row[2], round(float(row[3]), 3) if row[3] is not None else None)
                for row in rows
            ]
        return [(row[0], row[1], row[2], None) for row in rows]

    async def list_images(self, listing_id: uuid.UUID) -> list[FoodImage]:
        stmt = (
            select(FoodImage)
            .where(FoodImage.listing_id == listing_id)
            .order_by(FoodImage.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_images_for_listings(
        self, listing_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[FoodImage]]:
        if not listing_ids:
            return {}
        stmt = (
            select(FoodImage)
            .where(FoodImage.listing_id.in_(listing_ids))
            .order_by(FoodImage.created_at.asc())
        )
        rows = list((await self.session.execute(stmt)).scalars().all())
        grouped: dict[uuid.UUID, list[FoodImage]] = {}
        for img in rows:
            grouped.setdefault(img.listing_id, []).append(img)
        return grouped

    async def count_images(self, listing_id: uuid.UUID) -> int:
        stmt = select(func.count(FoodImage.id)).where(FoodImage.listing_id == listing_id)
        return int((await self.session.execute(stmt)).scalar_one())

    async def get_pending_requests_for_update(
        self, listing_id: uuid.UUID
    ) -> list[DonationRequest]:
        stmt = (
            select(DonationRequest)
            .where(
                DonationRequest.listing_id == listing_id,
                DonationRequest.status == "pending",
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_listing_allocations_for_update(
        self, listing_id: uuid.UUID
    ) -> list[Allocation]:
        stmt = (
            select(Allocation)
            .where(Allocation.listing_id == listing_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_expired_published_listing_ids(
        self, now: datetime | None = None
    ) -> list[uuid.UUID]:
        ts = now or datetime.now(UTC)
        stmt = select(FoodListing.id).where(
            FoodListing.lifecycle_status == "published",
            FoodListing.pickup_end_at <= ts,
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def record_status_history(
        self,
        *,
        listing_id: uuid.UUID,
        from_status: str | None,
        to_status: str,
        actor_id: uuid.UUID | None,
        reason: str | None = None,
    ) -> ListingStatusHistory:
        entry = ListingStatusHistory(
            listing_id=listing_id,
            from_status=from_status,
            to_status=to_status,
            actor_id=actor_id,
            reason=reason,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def add_image(
        self,
        *,
        listing_id: uuid.UUID,
        storage_key: str,
        content_type: str,
        size_bytes: int,
    ) -> FoodImage:
        img = FoodImage(
            listing_id=listing_id,
            storage_key=storage_key,
            content_type=content_type,
            size_bytes=size_bytes,
        )
        self.session.add(img)
        await self.session.flush()
        return img
