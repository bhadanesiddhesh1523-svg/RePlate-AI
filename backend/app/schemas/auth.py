import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GoogleAuthRequest(BaseModel):
    """Payload containing the Google Identity Services ID token credential."""

    model_config = ConfigDict(extra="forbid")

    credential: str = Field(min_length=10)


class AccountDeletionRequest(BaseModel):
    """User-initiated account deletion request (DPDP Act readiness)."""

    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class AccountDeletionResponse(BaseModel):
    """Acknowledgement for account deletion request."""

    user_id: uuid.UUID
    status: str
    requested_at: datetime
    message: str


class MembershipSummary(BaseModel):
    """DB-derived organization membership summary."""

    organization_id: uuid.UUID
    organization_type: str
    verification_status: str
    membership_role: str


class MeResponse(BaseModel):
    """Current authenticated user profile and DB-derived roles."""

    id: uuid.UUID
    email: str
    display_name: str
    avatar_url: str | None
    preferred_language: str
    is_platform_admin: bool
    memberships: list[MembershipSummary]
    volunteer_status: str | None


class AuthConfigResponse(BaseModel):
    """Public OAuth configuration status (never includes secrets)."""

    google_enabled: bool
    google_client_id: str | None


class AuthSessionResponse(BaseModel):
    """Session response returned after Google sign-in or refresh."""

    user: MeResponse
    csrf_token: str
