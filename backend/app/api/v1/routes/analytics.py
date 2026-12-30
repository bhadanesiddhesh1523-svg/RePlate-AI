from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.phase9 import ImpactAnalyticsResponse
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/impact", response_model=ImpactAnalyticsResponse)
async def get_impact_analytics(
    user: CurrentUser,
    session: DbSession,
) -> ImpactAnalyticsResponse:
    return await AnalyticsService(session).get_impact(user)
