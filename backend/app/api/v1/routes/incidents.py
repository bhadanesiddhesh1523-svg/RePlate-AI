from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_csrf
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.phase9 import IncidentCreateRequest, IncidentResponse
from app.services.incident_service import IncidentService

router = APIRouter(prefix="/incidents", tags=["incidents"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def report_incident(
    payload: IncidentCreateRequest,
    user: CurrentUser,
    session: DbSession,
) -> IncidentResponse:
    return await IncidentService(session).report_incident(user, payload)
