import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Organization(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Donor or NGO organization with verification status and coarse/exact location."""

    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("type IN ('donor', 'ngo')", name="type"),
        CheckConstraint(
            "donor_kind IS NULL OR donor_kind IN "
            "('restaurant', 'hotel', 'canteen', 'caterer', 'event')",
            name="donor_kind",
        ),
        CheckConstraint(
            "verification_status IN ('draft', 'submitted', 'approved', 'rejected', 'suspended')",
            name="verification_status",
        ),
        Index("ix_organizations_public_coords", "public_lat", "public_lon"),
    )

    type: Mapped[str] = mapped_column(Text, nullable=False)
    donor_kind: Mapped[str | None] = mapped_column(Text, nullable=True)
    legal_name: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    address_line: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(Text, nullable=False)
    postal_code: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    public_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    public_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(Text, default="draft", nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class OrganizationMember(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """User membership within an organization."""

    __tablename__ = "organization_members"
    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="uq_org_members_org_user"),
        CheckConstraint("membership_role IN ('owner', 'manager', 'staff')", name="membership_role"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    membership_role: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class OrganizationDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Private verification document metadata stored in object storage."""

    __tablename__ = "organization_documents"
    __table_args__ = (
        CheckConstraint("size_bytes > 0", name="size_bytes_positive"),
        CheckConstraint(
            "review_status IN ('pending', 'approved', 'rejected')", name="review_status"
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    document_type: Mapped[str] = mapped_column(Text, nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    review_status: Mapped[str] = mapped_column(Text, default="pending", nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class NgoPreference(Base, TimestampMixin):
    """Matching preferences and capacity profile for an NGO organization."""

    __tablename__ = "ngo_preferences"
    __table_args__ = (
        CheckConstraint("max_daily_capacity >= 0", name="max_daily_capacity_non_negative"),
        CheckConstraint("service_radius_km > 0", name="service_radius_positive"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    accepted_diets: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, nullable=False)
    accepted_categories: Mapped[list[str]] = mapped_column(
        ARRAY(Text), default=list, nullable=False
    )
    max_daily_capacity: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    capacity_unit: Mapped[str] = mapped_column(Text, default="kg", nullable=False)
    service_radius_km: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    operating_hours: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    has_cold_storage: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_transport: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class VolunteerProfile(Base, TimestampMixin):
    """Volunteer availability, coarse location, and admin vetting status."""

    __tablename__ = "volunteer_profiles"
    __table_args__ = (
        CheckConstraint("service_radius_km > 0", name="service_radius_positive"),
        CheckConstraint(
            "verification_status IN ('pending', 'approved', 'rejected', 'suspended')",
            name="verification_status",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    availability: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    service_radius_km: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    coarse_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    coarse_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_vehicle: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verification_status: Mapped[str] = mapped_column(Text, default="pending", nullable=False)
