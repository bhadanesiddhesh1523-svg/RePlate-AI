from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    get_current_user,
    require_csrf,
    require_origin_if_present,
)
from app.core.rate_limit import rate_limit_auth_ip
from app.db.session import get_db_session
from app.models.identity import Consent, User
from app.schemas.auth import (
    AccountDeletionRequest,
    AccountDeletionResponse,
    AuthConfigResponse,
    AuthSessionResponse,
    GoogleAuthRequest,
    MeResponse,
)
from app.schemas.delivery import ConsentCreateRequest, ConsentResponse
from app.schemas.organization import MeUpdateRequest
from app.services.auth_service import AuthService

router = APIRouter(tags=["auth"])


def _set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    settings = get_settings()
    secure_cookie = settings.APP_ENV != "development"
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=secure_cookie,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_MINUTES * 60,
        path="/api/v1",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure_cookie,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_DAYS * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure_cookie,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/api/v1")
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/v1/auth")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")


@router.get("/auth/config", response_model=AuthConfigResponse)
async def get_auth_config() -> AuthConfigResponse:
    """Return public OAuth configuration status (never exposes client secret)."""
    settings = get_settings()
    client_id = settings.configured_google_client_id
    return AuthConfigResponse(
        google_enabled=client_id is not None,
        google_client_id=client_id,
    )


@router.post(
    "/auth/google",
    response_model=AuthSessionResponse,
    dependencies=[Depends(require_origin_if_present), Depends(rate_limit_auth_ip)],
)
async def google_login(
    payload: GoogleAuthRequest,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    service = AuthService(session)
    auth_resp, access_token, raw_refresh = await service.sign_in_with_google(
        payload.credential
    )
    _set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=raw_refresh,
        csrf_token=auth_resp.csrf_token,
    )
    return auth_resp


@router.post(
    "/auth/refresh",
    response_model=AuthSessionResponse,
    dependencies=[Depends(require_csrf), Depends(rate_limit_auth_ip)],
)
async def refresh_session(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
) -> AuthSessionResponse:
    service = AuthService(session)
    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    auth_resp, access_token, new_refresh = await service.rotate_refresh_token(raw_refresh)
    _set_auth_cookies(
        response,
        access_token=access_token,
        refresh_token=new_refresh,
        csrf_token=auth_resp.csrf_token,
    )
    return auth_resp


@router.post(
    "/auth/logout",
    status_code=204,
    dependencies=[Depends(require_csrf)],
)
async def logout(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
) -> None:
    service = AuthService(session)
    await service.logout(request.cookies.get(REFRESH_COOKIE_NAME))
    _clear_auth_cookies(response)


@router.get("/me", response_model=MeResponse)
async def get_me(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    service = AuthService(session)
    return await service.build_me_response(user)


@router.patch(
    "/me",
    response_model=MeResponse,
    dependencies=[Depends(require_csrf)],
)
async def update_me(
    payload: MeUpdateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language
    await session.commit()
    await session.refresh(user)
    return await AuthService(session).build_me_response(user)


@router.post(
    "/me/consents",
    response_model=ConsentResponse,
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
async def record_consent(
    payload: ConsentCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ConsentResponse:
    consent = Consent(
        user_id=user.id,
        consent_type=payload.consent_type,
        version=payload.version.strip(),
    )
    session.add(consent)
    await session.commit()
    await session.refresh(consent)
    return ConsentResponse(
        id=consent.id,
        user_id=consent.user_id,
        consent_type=consent.consent_type,
        version=consent.version,
        granted_at=consent.granted_at,
        revoked_at=consent.revoked_at,
    )


@router.post(
    "/me/deletion-request",
    response_model=AccountDeletionResponse,
    status_code=202,
    dependencies=[Depends(require_csrf)],
)
async def request_account_deletion(
    response: Response,
    payload: AccountDeletionRequest | None = None,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> AccountDeletionResponse:
    service = AuthService(session)
    requested_at = await service.request_account_deletion(
        user=user,
        reason=payload.reason if payload else None,
    )
    _clear_auth_cookies(response)
    return AccountDeletionResponse(
        user_id=user.id,
        status="deletion_requested",
        requested_at=requested_at,
        message=(
            "Your account deletion request has been recorded and active sessions revoked. "
            "Final retention/erasure timelines are subject to legal review."
        ),
    )
