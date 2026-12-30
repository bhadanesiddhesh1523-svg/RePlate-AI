import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class FoodListing(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Surplus food listing with server-enforced quantity and deadline invariants."""

    __tablename__ = "food_listings"
    __table_args__ = (
        CheckConstraint("quantity_total > 0", name="quantity_total_positive"),
        CheckConstraint(
            "quantity_available >= 0 AND quantity_available <= quantity_total",
            name="quantity_available_bounds",
        ),
        CheckConstraint("pickup_start_at < pickup_end_at", name="pickup_window_order"),
        CheckConstraint(
            "pickup_end_at <= declared_last_consumption_at",
            name="pickup_before_consumption_deadline",
        ),
        CheckConstraint(
            "lifecycle_status IN ('draft', 'published', 'closed', "
            "'cancelled', 'expired', 'incident_review')",
            name="lifecycle_status",
        ),
        Index(
            "ix_food_listings_published_pickup_end",
            "lifecycle_status",
            "pickup_end_at",
            postgresql_where=text("lifecycle_status = 'published'"),
        ),
        Index("ix_food_listings_donor_org_id", "donor_org_id"),
    )

    ticket_code: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    donor_org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    diet_type: Mapped[str] = mapped_column(Text, nullable=False)
    quantity_total: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    quantity_available: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    prepared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    declared_last_consumption_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    pickup_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pickup_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    storage_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    lifecycle_status: Mapped[str] = mapped_column(Text, default="draft", nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    row_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class FoodSafetyRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Donor-declared food safety and allergen record (one per listing)."""

    __tablename__ = "food_safety_records"

    listing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("food_listings.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    food_source: Mapped[str] = mapped_column(Text, nullable=False)
    preparation_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_consumption_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    allergens: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, nullable=False)
    allergens_known: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    storage_condition: Mapped[str] = mapped_column(Text, nullable=False)
    handling_declaration: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_packaged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    package_label_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    declaration_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    declared_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    review_flags: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)


class FoodImage(Base, UUIDPrimaryKeyMixin):
    """Food image metadata; ai_draft_metadata is advisory only and never a safety claim."""

    __tablename__ = "food_images"
    __table_args__ = (CheckConstraint("size_bytes > 0", name="size_bytes_positive"),)

    listing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("food_listings.id", ondelete="CASCADE"), nullable=False
    )
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    content_type: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    ai_draft_metadata: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class ListingStatusHistory(Base, UUIDPrimaryKeyMixin):
    """Append-only history of listing lifecycle transitions."""

    __tablename__ = "listing_status_history"

    listing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("food_listings.id", ondelete="CASCADE"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    to_status: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
