import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.core.pagination import decode_cursor, encode_cursor
from app.db.session import get_db_session
from app.models.identity import User
from app.repositories.allocation_repo import AllocationRepository
from app.schemas.allocation import (
    AllocationResponse,
    DonationRequestAccept,
    DonationRequestCreate,
    DonationRequestDecline,
    DonationRequestResponse,
)
from app.services.allocation_service import AllocationService, _to_request_response

router = APIRouter(tags=["requests"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.post(
    "/donations/{listing_id}/requests",
    response_model=DonationRequestResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def create_donation_request(
    listing_id: uuid.UUID,
    payload: DonationRequestCreate,
    idempotency_key: Annotated[
        str, Header(..., alias="Idempotency-Key", min_length=4, max_length=128)
    ],
    user: CurrentUser,
    session: DbSession,
) -> DonationRequestResponse:
    return await AllocationService(session).create_request(
        listing_id=listing_id,
        user=user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.get("/requests", response_model=list[DonationRequestResponse])
async def list_requests(
    response: Response,
    user: CurrentUser,
    session: DbSession,
    listing_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
) -> list[DonationRequestResponse]:
    decoded = decode_cursor(cursor) if cursor else None
    rows = await AllocationRepository(session).list_requests_for_user(
        user.id,
        is_admin=user.is_platform_admin,
        listing_id=listing_id,
        limit=limit,
        cursor=decoded,
    )
    if len(rows) == limit:
        last = rows[-1]
        response.headers["X-Next-Cursor"] = encode_cursor(last.created_at, last.id)
    return [_to_request_response(r) for r in rows]


@router.post(
    "/requests/{request_id}/accept",
    response_model=AllocationResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def accept_request(
    request_id: uuid.UUID,
    idempotency_key: Annotated[
        str, Header(..., alias="Idempotency-Key", min_length=4, max_length=128)
    ],
    user: CurrentUser,
    session: DbSession,
    payload: DonationRequestAccept | None = None,
) -> AllocationResponse:
    return await AllocationService(session).accept_request(
        request_id=request_id,
        user=user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/requests/{request_id}/decline",
    response_model=DonationRequestResponse,
    dependencies=[Depends(require_csrf)],
)
async def decline_request(
    request_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
    payload: DonationRequestDecline | None = None,
) -> DonationRequestResponse:
    return await AllocationService(session).decline_or_cancel_request(
        request_id=request_id,
        user=user,
        target_status="rejected",
        reason=payload.reason if payload else None,
    )


@router.post(
    "/requests/{request_id}/cancel",
    response_model=DonationRequestResponse,
    dependencies=[Depends(require_csrf)],
)
async def cancel_request(
    request_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> DonationRequestResponse:
    return await AllocationService(session).decline_or_cancel_request(
        request_id=request_id,
        user=user,
        target_status="cancelled",
    )
