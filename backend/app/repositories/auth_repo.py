import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity import AuthAccount, RefreshSession, User
from app.models.organization import Organization, OrganizationMember, VolunteerProfile


class AuthRepository:
    """Data-access operations for authentication, sessions, and role lookup."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_account_by_provider(
        self, provider: str, provider_subject: str
    ) -> AuthAccount | None:
        stmt = select(AuthAccount).where(
            AuthAccount.provider == provider,
            AuthAccount.provider_subject == provider_subject,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_account_by_user_and_provider(
        self, user_id: uuid.UUID, provider: str
    ) -> AuthAccount | None:
        stmt = select(AuthAccount).where(
            AuthAccount.user_id == user_id,
            AuthAccount.provider == provider,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_user_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create_user_with_google(
        self,
        *,
        provider_subject: str,
        email: str,
        display_name: str,
        avatar_url: str | None,
    ) -> User:
        now = datetime.now(UTC)
        user = User(
            email=email,
            display_name=display_name,
            avatar_url=avatar_url,
            last_login_at=now,
        )
        self.session.add(user)
        await self.session.flush()
        account = AuthAccount(
            user_id=user.id,
            provider="google",
            provider_subject=provider_subject,
        )
        self.session.add(account)
        await self.session.flush()
        return user

    async def link_google_account(
        self, *, user_id: uuid.UUID, provider_subject: str
    ) -> AuthAccount:
        account = AuthAccount(
            user_id=user_id,
            provider="google",
            provider_subject=provider_subject,
        )
        self.session.add(account)
        await self.session.flush()
        return account

    async def create_refresh_session(
        self,
        *,
        user_id: uuid.UUID,
        token_hash: str,
        family_id: uuid.UUID,
        expires_at: datetime,
        rotated_from_id: uuid.UUID | None = None,
    ) -> RefreshSession:
        record = RefreshSession(
            user_id=user_id,
            token_hash=token_hash,
            family_id=family_id,
            expires_at=expires_at,
            rotated_from_id=rotated_from_id,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def get_refresh_session_by_hash(
        self, token_hash: str
    ) -> RefreshSession | None:
        stmt = (
            select(RefreshSession)
            .where(RefreshSession.token_hash == token_hash)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def revoke_refresh_family(self, family_id: uuid.UUID) -> None:
        now = datetime.now(UTC)
        stmt = (
            update(RefreshSession)
            .where(
                RefreshSession.family_id == family_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await self.session.execute(stmt)

    async def list_active_memberships(
        self, user_id: uuid.UUID
    ) -> list[tuple[OrganizationMember, Organization]]:
        stmt = (
            select(OrganizationMember, Organization)
            .join(Organization, Organization.id == OrganizationMember.organization_id)
            .where(
                OrganizationMember.user_id == user_id,
                OrganizationMember.active.is_(True),
            )
        )
        return list((await self.session.execute(stmt)).all())

    async def get_volunteer_profile(self, user_id: uuid.UUID) -> VolunteerProfile | None:
        return await self.session.get(VolunteerProfile, user_id)
