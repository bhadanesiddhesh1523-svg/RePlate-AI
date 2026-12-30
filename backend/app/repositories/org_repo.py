import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import User
from app.models.organization import (
    Organization,
    OrganizationDocument,
    OrganizationMember,
    VolunteerProfile,
)


class OrganizationRepository:
    """Data-access layer for organizations, memberships, documents, and volunteers."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, org_id: uuid.UUID) -> Organization | None:
        return await self.session.get(Organization, org_id)

    async def get_member(
        self, org_id: uuid.UUID, user_id: uuid.UUID
    ) -> OrganizationMember | None:
        stmt = select(OrganizationMember).where(
            OrganizationMember.organization_id == org_id,
            OrganizationMember.user_id == user_id,
            OrganizationMember.active.is_(True),
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_user_organizations(self, user_id: uuid.UUID) -> list[Organization]:
        stmt = (
            select(Organization)
            .join(OrganizationMember, OrganizationMember.organization_id == Organization.id)
            .where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.active.is_(True),
            )
            .order_by(Organization.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_documents(self, org_id: uuid.UUID) -> list[OrganizationDocument]:
        stmt = (
            select(OrganizationDocument)
            .where(OrganizationDocument.organization_id == org_id)
            .order_by(OrganizationDocument.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_user_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email.strip().lower())
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_submitted_organizations(self) -> list[Organization]:
        stmt = (
            select(Organization)
            .where(Organization.verification_status == "submitted")
            .order_by(Organization.updated_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def list_pending_volunteers(self) -> list[VolunteerProfile]:
        stmt = (
            select(VolunteerProfile)
            .where(VolunteerProfile.verification_status == "pending")
            .order_by(VolunteerProfile.created_at.asc())
        )
        return list((await self.session.execute(stmt)).scalars().all())
