import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.core.pagination import decode_cursor, encode_cursor
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.phase9 import NotificationInboxResponse, NotificationResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("", response_model=NotificationInboxResponse)
async def list_notifications(
    response: Response,
    user: CurrentUser,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
) -> NotificationInboxResponse:
    decoded = decode_cursor(cursor) if cursor else None
    inbox = await NotificationService(session).list_inbox(user, limit=limit, cursor=decoded)
    if len(inbox.items) == limit:
        last = inbox.items[-1]
        response.headers["X-Next-Cursor"] = encode_cursor(last.created_at, last.id)
    return inbox


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    dependencies=[Depends(require_csrf)],
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> NotificationResponse:
    return await NotificationService(session).mark_read(notification_id, user)
