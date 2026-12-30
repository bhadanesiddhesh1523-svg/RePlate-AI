import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db_session
from app.models.identity import User
from app.schemas.delivery import MatchRecommendationResponse
from app.services.matching_service import MatchingService

router = APIRouter(prefix="/matching", tags=["matching"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@router.get("/recommendations", response_model=list[MatchRecommendationResponse])
async def get_recommendations(
    user: CurrentUser,
    session: DbSession,
    ngo_org_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[MatchRecommendationResponse]:
    return await MatchingService(session).recommend_for_ngo(
        user=user, ngo_org_id=ngo_org_id, limit=limit
    )
