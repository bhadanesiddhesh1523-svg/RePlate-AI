import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.allocation import Allocation
from app.models.delivery import Delivery, DeliveryEvent, HandoverToken
from app.models.identity import User
from app.models.listing import FoodListing
from app.models.organization import Organization, OrganizationMember, VolunteerProfile


class DeliveryRepository:
    """Data-access layer for deliveries, events, and handover tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_delivery(self, delivery_id: uuid.UUID) -> Delivery | None:
        return await self.session.get(Delivery, delivery_id)

    async def get_delivery_for_update(self, delivery_id: uuid.UUID) -> Delivery | None:
        stmt = (
            select(Delivery)
            .where(Delivery.id == delivery_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_active_delivery_for_allocation(
        self, allocation_id: uuid.UUID
    ) -> Delivery | None:
        stmt = select(Delivery).where(
            Delivery.allocation_id == allocation_id,
            Delivery.status.not_in(("cancelled", "failed")),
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

    async def get_allocation(self, allocation_id: uuid.UUID) -> Allocation | None:
        return await self.session.get(Allocation, allocation_id)

    async def get_listing(self, listing_id: uuid.UUID) -> FoodListing | None:
        return await self.session.get(FoodListing, listing_id)

    async def get_org(self, org_id: uuid.UUID) -> Organization | None:
        return await self.session.get(Organization, org_id)

    async def get_volunteer_profile(self, user_id: uuid.UUID) -> VolunteerProfile | None:
        return await self.session.get(VolunteerProfile, user_id)

    async def list_approved_volunteers(self) -> list[tuple[VolunteerProfile, User]]:
        stmt = (
            select(VolunteerProfile, User)
            .join(User, User.id == VolunteerProfile.user_id)
            .where(
                VolunteerProfile.verification_status == "approved",
                User.status == "active",
            )
            .order_by(User.display_name.asc())
        )
        return [(row[0], row[1]) for row in (await self.session.execute(stmt)).all()]

    async def is_active_member(self, org_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        stmt = select(OrganizationMember.id).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user_id,
            OrganizationMember.active.is_(True),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none() is not None

    async def get_active_handover_token_for_update(
        self, delivery_id: uuid.UUID, stage: str
    ) -> HandoverToken | None:
        stmt = (
            select(HandoverToken)
            .where(
                HandoverToken.delivery_id == delivery_id,
                HandoverToken.stage == stage,
                HandoverToken.used_at.is_(None),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def invalidate_active_handover_tokens(
        self, delivery_id: uuid.UUID, stage: str, now: datetime
    ) -> None:
        stmt = (
            select(HandoverToken)
            .where(
                HandoverToken.delivery_id == delivery_id,
                HandoverToken.stage == stage,
                HandoverToken.used_at.is_(None),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        for token in (await self.session.execute(stmt)).scalars().all():
            token.used_at = now
        await self.session.flush()

    async def list_events(self, delivery_id: uuid.UUID) -> list[DeliveryEvent]:
        stmt = (
            select(DeliveryEvent)
            .where(DeliveryEvent.delivery_id == delivery_id)
            .order_by(DeliveryEvent.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_deliveries_for_user(
        self,
        user_id: uuid.UUID,
        *,
        is_admin: bool = False,
        volunteer_only: bool = False,
    ) -> list[Delivery]:
        stmt = select(Delivery).order_by(Delivery.created_at.desc()).limit(100)
        if volunteer_only:
            stmt = stmt.where(Delivery.volunteer_id == user_id)
            return list((await self.session.execute(stmt)).scalars().all())

        if is_admin:
            return list((await self.session.execute(stmt)).scalars().all())

        org_ids_stmt = select(OrganizationMember.organization_id).where(
            OrganizationMember.user_id == user_id,
            OrganizationMember.active.is_(True),
        )
        org_ids = list((await self.session.execute(org_ids_stmt)).scalars().all())
        stmt = stmt.join(Allocation, Allocation.id == Delivery.allocation_id).join(
            FoodListing, FoodListing.id == Allocation.listing_id
        )
        if org_ids:
            stmt = stmt.where(
                (Delivery.volunteer_id == user_id)
                | (Allocation.ngo_org_id.in_(org_ids))
                | (FoodListing.donor_org_id.in_(org_ids))
            )
        else:
            stmt = stmt.where(Delivery.volunteer_id == user_id)
        return list((await self.session.execute(stmt)).scalars().all())
