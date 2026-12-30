import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class NotificationResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    type: str
    payload: dict[str, Any]
    dedupe_key: str
    read_at: datetime | None
    delivery_state: str
    created_at: datetime


class NotificationInboxResponse(BaseModel):
    email_configured: bool
    items: list[NotificationResponse]


class IncidentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing_id: uuid.UUID | None = None
    delivery_id: uuid.UUID | None = None
    category: Literal[
        "suspected_spoilage",
        "incorrect_declaration",
        "allergen_issue",
        "packaging_label_issue",
        "temperature_storage_issue",
        "no_show_pickup_failure",
        "suspicious_organization",
        "quantity_anomaly",
        "other",
    ]
    description: str = Field(min_length=5, max_length=1000)


class IncidentResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["reviewing", "resolved", "dismissed"]
    resolution_note: str = Field(min_length=2, max_length=500)
    listing_action: Literal["none", "resume_published", "close", "cancel"] = "none"


class IncidentResponse(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID | None
    delivery_id: uuid.UUID | None
    reporter_id: uuid.UUID
    category: str
    description: str
    status: str
    resolved_by: uuid.UUID | None
    resolved_at: datetime | None
    resolution_note: str | None
    created_at: datetime


class AppConfigResponse(BaseModel):
    key: str
    value: dict[str, Any]
    version: int
    updated_at: datetime


class AppConfigUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: dict[str, Any]


class JobRunResponse(BaseModel):
    id: uuid.UUID
    job_name: str
    status: str
    processed_count: int
    lock_acquired: bool
    started_at: datetime
    finished_at: datetime | None
    error: str | None = None


class AlternateNgoSuggestion(BaseModel):
    ngo_org_id: uuid.UUID
    display_name: str
    city: str
    distance_km: float | None
    service_radius_km: float


class CategoryDemandSummary(BaseModel):
    category: str
    records: int
    total_requested: Decimal
    total_served: Decimal
    unit: str


class DemandForecastSummary(BaseModel):
    status: Literal["insufficient_data", "baseline_available"]
    coverage_days: int
    required_days: int
    predicted_next_day_qty: float | None
    mae: float | None
    rmse: float | None
    uncertainty_note: str
    evaluation_plan: str


class ImpactAnalyticsResponse(BaseModel):
    posted_quantity: Decimal
    requested_quantity: Decimal
    allocated_quantity: Decimal
    collected_quantity: Decimal
    distributed_quantity: Decimal
    has_recipient_confirmation: bool
    at_risk_listings_count: int
    failed_or_cancelled_deliveries_count: int
    organizations_awaiting_verification: int
    open_incidents_count: int
    demand_records_count: int
    demand_by_category: list[CategoryDemandSummary]
    forecast: DemandForecastSummary
    server_time: datetime
