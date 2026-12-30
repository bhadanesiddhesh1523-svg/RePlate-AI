import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class FoodSafetyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_source: str = Field(min_length=2, max_length=160)
    allergens: list[str] = Field(default_factory=list)
    allergens_known: bool = False
    storage_condition: str = Field(min_length=2, max_length=120)
    handling_declaration: bool = False
    is_packaged: bool = False
    package_label_notes: str | None = Field(default=None, max_length=400)


class DonationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    donor_org_id: uuid.UUID
    title: str = Field(min_length=3, max_length=180)
    description: str | None = Field(default=None, max_length=1000)
    category: str = Field(min_length=2, max_length=80)
    diet_type: str = Field(min_length=2, max_length=40)
    quantity_total: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    unit: str = Field(min_length=1, max_length=20)
    prepared_at: datetime
    declared_last_consumption_at: datetime
    pickup_start_at: datetime
    pickup_end_at: datetime
    storage_notes: str | None = Field(default=None, max_length=400)
    safety: FoodSafetyCreate


class DonationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, max_length=1000)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    diet_type: str | None = Field(default=None, min_length=2, max_length=40)
    quantity_total: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    prepared_at: datetime | None = None
    pickup_start_at: datetime | None = None
    pickup_end_at: datetime | None = None
    declared_last_consumption_at: datetime | None = None
    storage_notes: str | None = Field(default=None, max_length=400)
    safety: FoodSafetyCreate | None = None


class DonationTransitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=400)


class FoodImageCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_type: str = Field(min_length=3, max_length=80)
    size_bytes: int = Field(gt=0)


class FoodImageScanRequest(BaseModel):
    """Post-upload content verification payload (base64 bytes)."""

    model_config = ConfigDict(extra="forbid")

    content_base64: str = Field(min_length=4, max_length=7_000_000)


class FoodImageScanResponse(BaseModel):
    image_id: uuid.UUID
    listing_id: uuid.UUID
    safe: bool
    detected_mime: str | None
    sha256: str
    malware_scan_status: str
    reason: str | None = None


class FoodImageResponse(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    storage_key: str
    content_type: str
    size_bytes: int
    storage_configured: bool
    upload_url: str | None = None
    upload_method: str | None = None
    upload_headers: dict[str, str] = Field(default_factory=dict)
    expires_in_seconds: int | None = None
    created_at: datetime


class DonationSafetySummary(BaseModel):
    food_source: str
    allergens: list[str]
    allergens_known: bool
    storage_condition: str
    handling_declaration: bool
    is_packaged: bool
    package_label_notes: str | None
    declaration_accepted_at: datetime | None


class DonationResponse(BaseModel):
    id: uuid.UUID
    ticket_code: str
    donor_org_id: uuid.UUID
    donor_name: str
    title: str
    description: str | None
    category: str
    diet_type: str
    quantity_total: Decimal
    quantity_available: Decimal
    unit: str
    prepared_at: datetime
    declared_last_consumption_at: datetime
    pickup_start_at: datetime
    pickup_end_at: datetime
    storage_notes: str | None
    lifecycle_status: str
    fulfilment_status: str
    urgency_level: str
    is_requestable: bool
    area_label: str
    public_lat: float | None
    public_lon: float | None
    distance_km: float | None = None
    exact_address: str | None = None
    contact_phone: str | None = None
    safety: DonationSafetySummary | None = None
    images: list[FoodImageResponse] = Field(default_factory=list)
    server_time: datetime
    created_at: datetime
