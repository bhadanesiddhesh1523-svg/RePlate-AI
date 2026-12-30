import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ConsentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent_type: Literal["terms", "privacy", "location", "donor_declaration"]
    version: str = Field(default="1.0", min_length=1, max_length=40)


class ConsentResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    consent_type: str
    version: str
    granted_at: datetime
    revoked_at: datetime | None


class GeocodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=3, max_length=250)


class GeocodeResponse(BaseModel):
    geocoding_configured: bool
    lat: float | None
    lon: float | None
    public_lat: float | None
    public_lon: float | None
    display_name: str | None


class DeliveryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allocation_id: uuid.UUID
    collector_type: Literal["volunteer", "ngo_staff", "donor_delivery"] = "volunteer"
    volunteer_id: uuid.UUID | None = None


class DeliveryAssignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    volunteer_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=400)


class DeliveryCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=2, max_length=400)


class DeliveryVerifyHandoverRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    otp_code: str | None = Field(default=None, min_length=6, max_length=12)
    qr_token: str | None = Field(default=None, min_length=8, max_length=128)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def require_code_or_qr(self) -> "DeliveryVerifyHandoverRequest":
        if not self.otp_code and not self.qr_token:
            raise ValueError("Provide either otp_code or qr_token.")
        return self


class DeliveryEventResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    actor_id: uuid.UUID | None
    note: str | None
    created_at: datetime


class DeliveryResponse(BaseModel):
    id: uuid.UUID
    allocation_id: uuid.UUID
    listing_id: uuid.UUID
    ticket_code: str
    listing_title: str
    collector_type: str
    volunteer_id: uuid.UUID | None
    status: str
    assigned_at: datetime | None
    accepted_at: datetime | None
    failed_reason: str | None
    pickup_area_label: str
    dropoff_area_label: str
    pickup_exact_address: str | None = None
    dropoff_exact_address: str | None = None
    pickup_contact_phone: str | None = None
    dropoff_contact_phone: str | None = None
    pickup_lat: float | None = None
    pickup_lon: float | None = None
    dropoff_lat: float | None = None
    dropoff_lon: float | None = None
    events: list[DeliveryEventResponse] = Field(default_factory=list)
    server_time: datetime
    created_at: datetime


class HandoverStubResponse(BaseModel):
    delivery_id: uuid.UUID
    stage: Literal["pickup", "dropoff"]
    ticket_code: str
    otp_code: str
    qr_token: str
    counterparty_label: str
    expires_at: datetime
    server_time: datetime


class AvailableVolunteerResponse(BaseModel):
    user_id: uuid.UUID
    display_name: str
    service_radius_km: float
    has_vehicle: bool
    coarse_lat: float | None
    coarse_lon: float | None
    availability: dict[str, object]


class MatchRecommendationResponse(BaseModel):
    listing_id: uuid.UUID
    ticket_code: str
    title: str
    donor_name: str
    area_label: str
    public_lat: float | None
    public_lon: float | None
    distance_km: float | None
    estimated_travel_minutes: int
    urgency_level: str
    quantity_available: Decimal
    unit: str
    pickup_end_at: datetime
    score: float
    weights_version: int
    breakdown: dict[str, float]
    server_time: datetime
