import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.core.pagination import decode_cursor, encode_cursor
from app.db.session import get_db_session
from app.models.identity import User
from app.repositories.allocation_repo import AllocationRepository
from app.schemas.allocation import AllocationReleaseRequest, AllocationResponse
from app.services.allocation_service import AllocationService, _to_allocation_response

router = APIRouter(prefix="/allocations", tags=["allocations"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("", response_model=list[AllocationResponse])
async def list_allocations(
    response: Response,
    user: CurrentUser,
    session: DbSession,
    listing_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
) -> list[AllocationResponse]:
    decoded = decode_cursor(cursor) if cursor else None
    rows = await AllocationRepository(session).list_allocations_for_user(
        user.id,
        is_admin=user.is_platform_admin,
        listing_id=listing_id,
        limit=limit,
        cursor=decoded,
    )
    if len(rows) == limit:
        last = rows[-1]
        response.headers["X-Next-Cursor"] = encode_cursor(last.reserved_at, last.id)
    now = datetime.now(UTC)
    return [_to_allocation_response(a, now) for a in rows]


@router.post(
    "/{allocation_id}/confirm",
    response_model=AllocationResponse,
    dependencies=[Depends(require_csrf)],
)
async def confirm_allocation(
    allocation_id: uuid.UUID,
    idempotency_key: Annotated[
        str, Header(..., alias="Idempotency-Key", min_length=4, max_length=128)
    ],
    user: CurrentUser,
    session: DbSession,
) -> AllocationResponse:
    return await AllocationService(session).confirm_allocation(
        allocation_id=allocation_id,
        user=user,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/{allocation_id}/release",
    response_model=AllocationResponse,
    dependencies=[Depends(require_csrf)],
)
async def release_allocation(
    allocation_id: uuid.UUID,
    payload: AllocationReleaseRequest,
    idempotency_key: Annotated[
        str, Header(..., alias="Idempotency-Key", min_length=4, max_length=128)
    ],
    user: CurrentUser,
    session: DbSession,
) -> AllocationResponse:
    return await AllocationService(session).release_allocation(
        allocation_id=allocation_id,
        user=user,
        reason=payload.reason,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/{allocation_id}/distribute",
    response_model=AllocationResponse,
    dependencies=[Depends(require_csrf)],
)
async def distribute_allocation(
    allocation_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> AllocationResponse:
    return await AllocationService(session).distribute_allocation(
        allocation_id=allocation_id,
        user=user,
    )
