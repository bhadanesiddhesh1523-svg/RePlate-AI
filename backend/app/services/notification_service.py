import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.identity import User
from app.models.operations import Notification
from app.models.organization import OrganizationMember
from app.schemas.phase9 import NotificationInboxResponse, NotificationResponse


async def notify_user_idempotent(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    notif_type: str,
    payload: dict[str, Any],
    dedupe_key: str,
) -> bool:
    """Insert a notification once per (user_id, dedupe_key); returns True if inserted."""
    settings = get_settings()
    delivery_state = "sent" if settings.EMAIL_PROVIDER_API_KEY.strip() else "in_app_only"
    stmt = (
        pg_insert(Notification)
        .values(
            id=uuid.uuid4(),
            user_id=user_id,
            type=notif_type,
            payload=payload,
            dedupe_key=dedupe_key,
            delivery_state=delivery_state,
            created_at=datetime.now(UTC),
        )
        .on_conflict_do_nothing(index_elements=["user_id", "dedupe_key"])
        .returning(Notification.id)
    )
    res = await session.execute(stmt)
    return res.scalar_one_or_none() is not None


async def notify_org_members_idempotent(
    session: AsyncSession,
    *,
    org_id: uuid.UUID,
    notif_type: str,
    payload: dict[str, Any],
    dedupe_key: str,
) -> int:
    """Send a dedupe-keyed notification to all active members of an organization."""
    stmt = select(OrganizationMember.user_id).where(
        OrganizationMember.organization_id == org_id,
        OrganizationMember.active.is_(True),
    )
    user_ids = list((await session.execute(stmt)).scalars().all())
    sent = 0
    for uid in user_ids:
        inserted = await notify_user_idempotent(
            session,
            user_id=uid,
            notif_type=notif_type,
            payload=payload,
            dedupe_key=dedupe_key,
        )
        if inserted:
            sent += 1
    return sent


class NotificationService:
    """User notification inbox and read-state management."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_inbox(
        self,
        user: User,
        limit: int = 50,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> NotificationInboxResponse:
        stmt = (
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
        )
        if cursor is not None:
            cursor_ts, cursor_id = cursor
            stmt = stmt.where(
                or_(
                    Notification.created_at < cursor_ts,
                    and_(
                        Notification.created_at == cursor_ts,
                        Notification.id < cursor_id,
                    ),
                )
            )
        stmt = stmt.limit(min(limit, 100))
        rows = list((await self.session.execute(stmt)).scalars().all())
        settings = get_settings()
        return NotificationInboxResponse(
            email_configured=bool(settings.EMAIL_PROVIDER_API_KEY.strip()),
            items=[
                NotificationResponse(
                    id=n.id,
                    user_id=n.user_id,
                    type=n.type,
                    payload=n.payload,
                    dedupe_key=n.dedupe_key,
                    read_at=n.read_at,
                    delivery_state=n.delivery_state,
                    created_at=n.created_at,
                )
                for n in rows
            ],
        )

    async def mark_read(self, notification_id: uuid.UUID, user: User) -> NotificationResponse:
        notif = await self.session.get(Notification, notification_id)
        if notif is None:
            raise AppError(
                code="NOTIFICATION_NOT_FOUND", message="Notification not found.", status_code=404
            )
        if notif.user_id != user.id:
            raise AppError(
                code="FORBIDDEN",
                message="Cannot mark another user's notification.",
                status_code=403,
            )
        if notif.read_at is None:
            notif.read_at = datetime.now(UTC)
            await self.session.commit()
            await self.session.refresh(notif)
        return NotificationResponse(
            id=notif.id,
            user_id=notif.user_id,
            type=notif.type,
            payload=notif.payload,
            dedupe_key=notif.dedupe_key,
            read_at=notif.read_at,
            delivery_state=notif.delivery_state,
            created_at=notif.created_at,
        )
