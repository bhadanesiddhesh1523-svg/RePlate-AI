import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class DonationRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ngo_org_id: uuid.UUID
    requested_quantity: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    message: str | None = Field(default=None, max_length=500)


class DonationRequestAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allocated_quantity: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)


class DonationRequestDecline(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=400)


class DonationRequestResponse(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    ngo_org_id: uuid.UUID
    requested_by: uuid.UUID
    requested_quantity: Decimal
    status: str
    message: str | None
    decided_at: datetime | None
    created_at: datetime


class AllocationReleaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=2, max_length=400)


class AllocationResponse(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    ngo_org_id: uuid.UUID
    request_id: uuid.UUID
    quantity: Decimal
    status: str
    reservation_expires_at: datetime
    reserved_at: datetime
    confirmed_at: datetime | None
    released_at: datetime | None
    release_reason: str | None
    server_time: datetime
