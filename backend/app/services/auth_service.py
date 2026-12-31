import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token, generate_opaque_token, hash_token
from app.models.identity import User
from app.repositories.auth_repo import AuthRepository
from app.schemas.auth import AuthSessionResponse, MembershipSummary, MeResponse

GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
GoogleVerifier = Callable[[str, str], dict[str, Any]]


def verify_google_id_token(credential: str, client_id: str) -> dict[str, Any]:
    """Verify Google ID token signature, issuer, audience, and expiry via google-auth."""
    request = google_requests.Request()
    claims: dict[str, Any] = google_id_token.verify_oauth2_token(  # type: ignore[no-untyped-call]
        credential,
        request,
        audience=client_id,
    )
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise ValueError("Invalid Google token issuer")
    return claims


class AuthService:
    """Authentication and token rotation use-cases."""

    def __init__(
        self,
        session: AsyncSession,
        google_verifier: GoogleVerifier | None = None,
    ) -> None:
        self.session = session
        self.repo = AuthRepository(session)
        self.google_verifier = google_verifier or verify_google_id_token

    async def build_me_response(self, user: User) -> MeResponse:
        memberships = await self.repo.list_active_memberships(user.id)
        volunteer = await self.repo.get_volunteer_profile(user.id)
        return MeResponse(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            avatar_url=user.avatar_url,
            preferred_language=user.preferred_language,
            is_platform_admin=user.is_platform_admin,
            memberships=[
                MembershipSummary(
                    organization_id=org.id,
                    organization_type=org.type,
                    verification_status=org.verification_status,
                    membership_role=member.membership_role,
                )
                for member, org in memberships
            ],
            volunteer_status=volunteer.verification_status if volunteer else None,
        )

    async def sign_in_with_google(
        self, credential: str
    ) -> tuple[AuthSessionResponse, str, str]:
        """Verify Google credential, link/create user by sub, and issue session tokens."""
        settings = get_settings()
        google_client_id = settings.configured_google_client_id
        if google_client_id is None:
            raise AppError(
                code="GOOGLE_AUTH_NOT_CONFIGURED",
                message=(
                    "Google Sign-In is not configured on this server. "
                    "Set GOOGLE_CLIENT_ID in backend/.env."
                ),
                status_code=503,
            )

        if not credential.strip():
            raise AppError(
                code="INVALID_GOOGLE_CREDENTIAL",
                message="Google credential is required.",
                status_code=401,
            )

        try:
            claims = self.google_verifier(credential, google_client_id)
        except Exception as exc:
            raise AppError(
                code="INVALID_GOOGLE_CREDENTIAL",
                message="Google credential is invalid or expired.",
                status_code=401,
            ) from exc

        if claims.get("email_verified") is not True:
            raise AppError(
                code="EMAIL_NOT_VERIFIED",
                message="Google account email must be verified.",
                status_code=401,
            )

        sub = str(claims.get("sub", "")).strip()
        email = str(claims.get("email", "")).strip().lower()
        if not sub or not email:
            raise AppError(
                code="INVALID_GOOGLE_CREDENTIAL",
                message="Google credential is missing required subject or email.",
                status_code=401,
            )

        display_name = str(claims.get("name") or email.split("@")[0])
        avatar_url = claims.get("picture")

        account = await self.repo.get_account_by_provider("google", sub)
        if account is not None:
            user = await self.repo.get_user_by_id(account.user_id)
            if user is None:
                raise AppError(code="USER_NOT_FOUND", message="User not found.", status_code=401)
            if not user.avatar_url and avatar_url:
                user.avatar_url = str(avatar_url)
        else:
            existing_user = await self.repo.get_user_by_email(email)
            if existing_user is not None:
                existing_google = await self.repo.get_account_by_user_and_provider(
                    existing_user.id, "google"
                )
                if existing_google is not None and existing_google.provider_subject != sub:
                    raise AppError(
                        code="ACCOUNT_PROVIDER_CONFLICT",
                        message=(
                            "This email is already linked to a different Google account."
                        ),
                        status_code=409,
                    )
                if existing_google is None:
                    try:
                        await self.repo.link_google_account(
                            user_id=existing_user.id, provider_subject=sub
                        )
                    except IntegrityError as exc:
                        await self.session.rollback()
                        linked = await self.repo.get_account_by_provider("google", sub)
                        if linked is None or linked.user_id != existing_user.id:
                            raise AppError(
                                code="ACCOUNT_PROVIDER_CONFLICT",
                                message=(
                                    "Could not link this Google account due to a conflict."
                                ),
                                status_code=409,
                            ) from exc
                user = existing_user
                if not user.avatar_url and avatar_url:
                    user.avatar_url = str(avatar_url)
            else:
                try:
                    user = await self.repo.create_user_with_google(
                        provider_subject=sub,
                        email=email,
                        display_name=display_name,
                        avatar_url=str(avatar_url) if avatar_url else None,
                    )
                except IntegrityError as exc:
                    # Handle concurrent first-time sign-in for the same Google sub/email safely
                    await self.session.rollback()
                    raced_account = await self.repo.get_account_by_provider("google", sub)
                    if raced_account is not None:
                        raced_user = await self.repo.get_user_by_id(raced_account.user_id)
                        if raced_user is None:
                            raise AppError(
                                code="USER_NOT_FOUND", message="User not found.", status_code=401
                            ) from exc
                        user = raced_user
                    else:
                        raced_user = await self.repo.get_user_by_email(email)
                        if raced_user is None:
                            raise AppError(
                                code="USER_CREATE_CONFLICT",
                                message="Could not complete sign-in. Please retry.",
                                status_code=409,
                            ) from exc
                        existing_google = await self.repo.get_account_by_user_and_provider(
                            raced_user.id, "google"
                        )
                        if (
                            existing_google is not None
                            and existing_google.provider_subject != sub
                        ):
                            raise AppError(
                                code="ACCOUNT_PROVIDER_CONFLICT",
                                message=(
                                    "This email is already linked to a different Google account."
                                ),
                                status_code=409,
                            ) from exc
                        user = raced_user

        if user.status != "active":
            raise AppError(
                code="USER_INACTIVE",
                message="This account is suspended or pending deletion.",
                status_code=403,
            )

        user.last_login_at = datetime.now(UTC)
        raw_refresh = generate_opaque_token()
        csrf_token = generate_opaque_token()
        family_id = uuid.uuid4()
        await self.repo.create_refresh_session(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            family_id=family_id,
            expires_at=datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_DAYS),
        )
        await self.session.commit()

        access_token = create_access_token(user_id=user.id)
        me = await self.build_me_response(user)
        return AuthSessionResponse(user=me, csrf_token=csrf_token), access_token, raw_refresh

    async def rotate_refresh_token(
        self, raw_refresh_token: str | None
    ) -> tuple[AuthSessionResponse, str, str]:
        """Rotate refresh token; revoke entire family on reuse."""
        if not raw_refresh_token:
            raise AppError(
                code="REFRESH_MISSING",
                message="Refresh session cookie is missing.",
                status_code=401,
            )

        existing = await self.repo.get_refresh_session_by_hash(hash_token(raw_refresh_token))
        if existing is None:
            raise AppError(
                code="REFRESH_INVALID",
                message="Refresh token is invalid.",
                status_code=401,
            )

        if existing.revoked_at is not None:
            await self.repo.revoke_refresh_family(existing.family_id)
            await self.session.commit()
            raise AppError(
                code="REFRESH_TOKEN_REUSED",
                message="Refresh token reuse detected; session family revoked.",
                status_code=401,
            )

        now = datetime.now(UTC)
        if existing.expires_at <= now:
            existing.revoked_at = now
            await self.session.commit()
            raise AppError(
                code="REFRESH_EXPIRED",
                message="Refresh session has expired.",
                status_code=401,
            )

        user = await self.repo.get_user_by_id(existing.user_id)
        if user is None or user.status != "active":
            await self.repo.revoke_refresh_family(existing.family_id)
            await self.session.commit()
            raise AppError(
                code="USER_INACTIVE",
                message="User account is inactive.",
                status_code=403,
            )

        settings = get_settings()
        existing.revoked_at = now
        new_raw_refresh = generate_opaque_token()
        csrf_token = generate_opaque_token()
        await self.repo.create_refresh_session(
            user_id=user.id,
            token_hash=hash_token(new_raw_refresh),
            family_id=existing.family_id,
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_DAYS),
            rotated_from_id=existing.id,
        )
        await self.session.commit()

        access_token = create_access_token(user_id=user.id)
        me = await self.build_me_response(user)
        return AuthSessionResponse(user=me, csrf_token=csrf_token), access_token, new_raw_refresh

    async def logout(self, raw_refresh_token: str | None) -> None:
        """Revoke the refresh token family on logout."""
        if not raw_refresh_token:
            return
        existing = await self.repo.get_refresh_session_by_hash(hash_token(raw_refresh_token))
        if existing is not None:
            await self.repo.revoke_refresh_family(existing.family_id)
            await self.session.commit()

    async def request_account_deletion(
        self, *, user: User, reason: str | None = None
    ) -> datetime:
        """Mark user deletion_requested, revoke all refresh sessions, and audit."""
        from sqlalchemy import update

        from app.models.identity import RefreshSession
        from app.repositories.audit_repo import AuditRepository

        now = datetime.now(UTC)
        before_status = user.status
        user.status = "deletion_requested"
        await self.session.execute(
            update(RefreshSession)
            .where(
                RefreshSession.user_id == user.id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await AuditRepository(self.session).record(
            actor_id=user.id,
            entity_type="user",
            entity_id=user.id,
            action="account_deletion_requested",
            before={"status": before_status},
            after={"status": "deletion_requested", "reason": reason.strip() if reason else None},
        )
        await self.session.commit()
        return now
