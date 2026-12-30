from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.rate_limit import ai_rate_limiter
from app.ai.schemas import (
    AiChatRequest,
    AiChatResponse,
    ExplainMatchRequest,
    ExplainMatchResponse,
    ListingAssistRequest,
    ListingAssistResponse,
)
from app.ai.service import AiAssistantService
from app.core.config import get_settings
from app.core.deps import get_current_user, require_csrf
from app.db.session import get_db_session
from app.models.identity import User

router = APIRouter(prefix="/ai", tags=["ai"])
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db_session)]


def _enforce_ai_rate_limit(user: User) -> None:
    settings = get_settings()
    ai_rate_limiter.check_and_consume(user.id, settings.AI_RATE_LIMIT_PER_MIN)


@router.post(
    "/listing-assist",
    response_model=ListingAssistResponse,
    dependencies=[Depends(require_csrf)],
)
async def listing_assist(
    payload: ListingAssistRequest,
    user: CurrentUser,
    session: DbSession,
) -> ListingAssistResponse:
    _enforce_ai_rate_limit(user)
    return await AiAssistantService(session).listing_assist(user=user, payload=payload)


@router.post(
    "/chat",
    response_model=AiChatResponse,
    dependencies=[Depends(require_csrf)],
)
async def ai_chat(
    payload: AiChatRequest,
    user: CurrentUser,
    session: DbSession,
) -> AiChatResponse:
    _enforce_ai_rate_limit(user)
    return await AiAssistantService(session).chat(user=user, payload=payload)


@router.post(
    "/explain-match",
    response_model=ExplainMatchResponse,
    dependencies=[Depends(require_csrf)],
)
async def explain_match(
    payload: ExplainMatchRequest,
    user: CurrentUser,
    session: DbSession,
) -> ExplainMatchResponse:
    _enforce_ai_rate_limit(user)
    return await AiAssistantService(session).explain_match(user=user, payload=payload)
