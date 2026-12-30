from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.core.errors import AppError
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.delivery import AvailableVolunteerResponse, DeliveryResponse
from app.schemas.organization import (
    VolunteerProfileResponse,
    VolunteerProfileUpsertRequest,
)
from app.services.delivery_service import DeliveryService
from app.services.org_service import OrganizationService

router = APIRouter(prefix="/volunteers", tags=["volunteers"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/me", response_model=VolunteerProfileResponse)
async def get_my_volunteer_profile(
    user: CurrentUser,
    session: DbSession,
) -> VolunteerProfileResponse:
    profile = await OrganizationService(session).get_my_volunteer_profile(user)
    if profile is None:
        raise AppError(
            code="VOLUNTEER_PROFILE_NOT_FOUND",
            message="Volunteer profile has not been created yet.",
            status_code=404,
        )
    return profile


@router.put(
    "/me",
    response_model=VolunteerProfileResponse,
    dependencies=[Depends(require_csrf)],
)
async def upsert_my_volunteer_profile(
    payload: VolunteerProfileUpsertRequest,
    user: CurrentUser,
    session: DbSession,
) -> VolunteerProfileResponse:
    return await OrganizationService(session).upsert_my_volunteer_profile(user, payload)


@router.get("/tasks", response_model=list[DeliveryResponse])
async def get_my_volunteer_tasks(
    user: CurrentUser,
    session: DbSession,
) -> list[DeliveryResponse]:
    return await DeliveryService(session).list_deliveries(user, volunteer_only=True)


@router.get("/available", response_model=list[AvailableVolunteerResponse])
async def list_available_volunteers(
    user: CurrentUser,
    session: DbSession,
) -> list[AvailableVolunteerResponse]:
    return await DeliveryService(session).list_available_volunteers(user)
