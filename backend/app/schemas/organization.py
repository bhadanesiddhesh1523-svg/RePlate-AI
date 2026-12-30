import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    preferred_language: Literal["en", "hi", "mr"] | None = None

    @field_validator("display_name")
    @classmethod
    def reject_blank_display_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("display_name cannot be empty or whitespace")
        return trimmed


class OrganizationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["donor", "ngo"]
    donor_kind: Literal["restaurant", "hotel", "canteen", "caterer", "event"] | None = None
    legal_name: str = Field(min_length=2, max_length=200)
    display_name: str = Field(min_length=2, max_length=160)
    address_line: str = Field(min_length=3, max_length=250)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    postal_code: str = Field(min_length=4, max_length=20)
    contact_phone: str | None = Field(default=None, max_length=30)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    location_consent: bool = False


class OrganizationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=160)
    address_line: str | None = Field(default=None, min_length=3, max_length=250)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    postal_code: str | None = Field(default=None, min_length=4, max_length=20)
    contact_phone: str | None = Field(default=None, max_length=30)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    location_consent: bool = False


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    type: str
    donor_kind: str | None
    legal_name: str
    display_name: str
    address_line: str
    city: str
    state: str
    postal_code: str
    public_lat: float | None
    public_lon: float | None
    contact_phone: str | None
    verification_status: str
    verified_at: datetime | None
    created_at: datetime


class OrganizationMemberAddRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=200)
    membership_role: Literal["manager", "staff"] = "staff"


class OrganizationMemberResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: uuid.UUID
    membership_role: str
    active: bool


class VerificationDocumentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: str = Field(min_length=2, max_length=80)
    content_type: str = Field(min_length=3, max_length=100)
    size_bytes: int = Field(gt=0)


class VerificationDocumentResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    document_type: str
    storage_key: str
    content_type: str
    size_bytes: int
    review_status: str
    storage_configured: bool
    created_at: datetime


class VolunteerProfileUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_radius_km: float = Field(default=10.0, gt=0, le=100)
    has_vehicle: bool = False
    coarse_lat: float | None = Field(default=None, ge=-90, le=90)
    coarse_lon: float | None = Field(default=None, ge=-180, le=180)
    location_consent: bool = False
    availability: dict[str, object] = Field(default_factory=dict)


class VolunteerProfileResponse(BaseModel):
    user_id: uuid.UUID
    service_radius_km: float
    has_vehicle: bool
    coarse_lat: float | None
    coarse_lon: float | None
    availability: dict[str, object]
    verification_status: str
