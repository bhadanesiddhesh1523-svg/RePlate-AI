import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import and_, desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_ctx
from app.models.operations import AuditLog


class AuditRepository:
    """Append-only audit log writer and reader."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(
        self,
        *,
        actor_id: uuid.UUID | None,
        entity_type: str,
        entity_id: uuid.UUID,
        action: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            before=before,
            after=after,
            request_id=request_id_ctx.get() or None,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def list_recent(
        self,
        limit: int = 50,
        cursor: tuple[datetime, uuid.UUID] | None = None,
    ) -> list[AuditLog]:
        stmt = select(AuditLog).order_by(desc(AuditLog.created_at), desc(AuditLog.id))
        if cursor is not None:
            cursor_ts, cursor_id = cursor
            stmt = stmt.where(
                or_(
                    AuditLog.created_at < cursor_ts,
                    and_(AuditLog.created_at == cursor_ts, AuditLog.id < cursor_id),
                )
            )
        stmt = stmt.limit(min(limit, 100))
        return list((await self.session.execute(stmt)).scalars().all())
