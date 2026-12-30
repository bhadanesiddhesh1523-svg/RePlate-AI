import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.delivery import (
    DeliveryAssignRequest,
    DeliveryCancelRequest,
    DeliveryCreateRequest,
    DeliveryResponse,
    DeliveryVerifyHandoverRequest,
    HandoverStubResponse,
)
from app.services.delivery_service import DeliveryService

router = APIRouter(prefix="/deliveries", tags=["deliveries"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.post(
    "",
    response_model=DeliveryResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def create_delivery(
    payload: DeliveryCreateRequest,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).create_delivery(user, payload)


@router.get("", response_model=list[DeliveryResponse])
async def list_deliveries(
    user: CurrentUser,
    session: DbSession,
) -> list[DeliveryResponse]:
    return await DeliveryService(session).list_deliveries(user)


@router.get("/{delivery_id}", response_model=DeliveryResponse)
async def get_delivery(
    delivery_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).get_delivery(delivery_id, user)


@router.post(
    "/{delivery_id}/assign",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def assign_volunteer(
    delivery_id: uuid.UUID,
    payload: DeliveryAssignRequest,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).assign_volunteer(
        delivery_id, user, payload, is_reassign=False
    )


@router.post(
    "/{delivery_id}/reassign",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def reassign_volunteer(
    delivery_id: uuid.UUID,
    payload: DeliveryAssignRequest,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).assign_volunteer(
        delivery_id, user, payload, is_reassign=True
    )


@router.post(
    "/{delivery_id}/accept",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def volunteer_accept_delivery(
    delivery_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).volunteer_progress(
        delivery_id, user, "accepted_by_volunteer"
    )


@router.post(
    "/{delivery_id}/arrive",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def volunteer_arrive_pickup(
    delivery_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).volunteer_progress(
        delivery_id, user, "pickup_arrived"
    )


@router.post(
    "/{delivery_id}/in-transit",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def volunteer_in_transit(
    delivery_id: uuid.UUID,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).volunteer_progress(
        delivery_id, user, "in_transit"
    )


@router.get("/{delivery_id}/handover-token", response_model=HandoverStubResponse)
async def issue_handover_token(
    delivery_id: uuid.UUID,
    stage: Annotated[str, Query(pattern="^(pickup|dropoff)$")],
    user: CurrentUser,
    session: DbSession,
) -> HandoverStubResponse:
    return await DeliveryService(session).issue_handover_stub(delivery_id, stage, user)


@router.post(
    "/{delivery_id}/verify-pickup",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def verify_pickup(
    delivery_id: uuid.UUID,
    payload: DeliveryVerifyHandoverRequest,
    idempotency_key: Annotated[
        str, Header(..., alias="Idempotency-Key", min_length=4, max_length=128)
    ],
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).verify_handover(
        delivery_id=delivery_id,
        stage="pickup",
        user=user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/{delivery_id}/verify-dropoff",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def verify_dropoff(
    delivery_id: uuid.UUID,
    payload: DeliveryVerifyHandoverRequest,
    idempotency_key: Annotated[
        str, Header(..., alias="Idempotency-Key", min_length=4, max_length=128)
    ],
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).verify_handover(
        delivery_id=delivery_id,
        stage="dropoff",
        user=user,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.post(
    "/{delivery_id}/cancel",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def cancel_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryCancelRequest,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).cancel_or_fail_delivery(
        delivery_id=delivery_id,
        user=user,
        target_status="cancelled",
        reason=payload.reason,
    )


@router.post(
    "/{delivery_id}/fail",
    response_model=DeliveryResponse,
    dependencies=[Depends(require_csrf)],
)
async def fail_delivery(
    delivery_id: uuid.UUID,
    payload: DeliveryCancelRequest,
    user: CurrentUser,
    session: DbSession,
) -> DeliveryResponse:
    return await DeliveryService(session).cancel_or_fail_delivery(
        delivery_id=delivery_id,
        user=user,
        target_status="failed",
        reason=payload.reason,
    )
