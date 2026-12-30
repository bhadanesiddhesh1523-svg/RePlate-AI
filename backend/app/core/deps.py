import uuid
from collections.abc import Callable

import jwt
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import decode_access_token, verify_csrf_tokens
from app.db.session import get_db_session
from app.models.identity import User
from app.models.organization import Organization, OrganizationMember, VolunteerProfile

ACCESS_COOKIE_NAME = "rb_access"
REFRESH_COOKIE_NAME = "rb_refresh"
CSRF_COOKIE_NAME = "rb_csrf"


async def require_origin_if_present(request: Request) -> None:
    """Enforce Origin allowlist when an Origin header is supplied."""
    origin = request.headers.get("Origin")
    if origin:
        settings = get_settings()
        if origin.rstrip("/") not in {o.rstrip("/") for o in settings.cors_origins}:
            raise AppError(
                code="ORIGIN_NOT_ALLOWED",
                message="Request origin is not permitted.",
                status_code=403,
            )


async def require_csrf(request: Request) -> None:
    """Enforce Origin allowlist (when present) and double-submit CSRF header on mutations."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    await require_origin_if_present(request)
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get("X-CSRF-Token")
    if not verify_csrf_tokens(cookie_token, header_token):
        raise AppError(
            code="CSRF_INVALID",
            message="Missing or invalid CSRF token.",
            status_code=403,
        )


async def get_current_user(
    request: Request,
    session: AsyncSession = Depends(get_db_session),
) -> User:
    """Authenticate user from HttpOnly access cookie and verify DB status."""
    token = request.cookies.get(ACCESS_COOKIE_NAME)
    if not token:
        raise AppError(
            code="UNAUTHENTICATED",
            message="Authentication is required.",
            status_code=401,
        )
    try:
        user_id = decode_access_token(token)
    except (jwt.PyJWTError, ValueError) as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Session token is invalid or expired.",
            status_code=401,
        ) from exc

    user = await session.get(User, user_id)
    if user is None or user.status != "active":
        raise AppError(
            code="USER_INACTIVE",
            message="User account is inactive or not found.",
            status_code=403,
        )
    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    """Require platform admin flag from DB."""
    if not user.is_platform_admin:
        raise AppError(
            code="FORBIDDEN_ADMIN",
            message="Platform administrator access required.",
            status_code=403,
        )
    return user


def require_org_role(
    *,
    org_type: str,
    allowed_roles: tuple[str, ...] = ("owner", "manager", "staff"),
    require_approved: bool = True,
) -> Callable[..., object]:
    """Dependency factory verifying active org membership and org type from DB."""

    async def _dependency(
        org_id: uuid.UUID,
        user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> OrganizationMember:
        stmt = (
            select(OrganizationMember, Organization)
            .join(Organization, Organization.id == OrganizationMember.organization_id)
            .where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.user_id == user.id,
                OrganizationMember.active.is_(True),
            )
        )
        row = (await session.execute(stmt)).first()
        if row is None:
            raise AppError(
                code="FORBIDDEN_ORG_MEMBERSHIP",
                message="Active organization membership is required.",
                status_code=403,
            )
        member, org = row
        if org.type != org_type:
            raise AppError(
                code="FORBIDDEN_ORG_TYPE",
                message=f"Organization must be of type {org_type}.",
                status_code=403,
            )
        if require_approved and org.verification_status != "approved":
            raise AppError(
                code="ORG_NOT_APPROVED",
                message="Organization must be approved before performing this action.",
                status_code=403,
            )
        if member.membership_role not in allowed_roles:
            raise AppError(
                code="FORBIDDEN_ORG_ROLE",
                message="Insufficient organization role.",
                status_code=403,
            )
        return member

    return _dependency


async def require_approved_volunteer(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> VolunteerProfile:
    """Require an approved volunteer profile from DB."""
    profile = await session.get(VolunteerProfile, user.id)
    if profile is None or profile.verification_status != "approved":
        raise AppError(
            code="VOLUNTEER_NOT_APPROVED",
            message="Approved volunteer profile required.",
            status_code=403,
        )
    return profile
