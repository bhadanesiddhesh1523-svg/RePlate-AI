import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Delivery(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Pickup and drop-off task for a confirmed allocation."""

    __tablename__ = "deliveries"
    __table_args__ = (
        CheckConstraint(
            "collector_type IN ('volunteer', 'ngo_staff', 'donor_delivery')",
            name="collector_type",
        ),
        CheckConstraint(
            "status IN ('assigned', 'accepted_by_volunteer', 'pickup_arrived', 'pickup_verified', "
            "'in_transit', 'dropoff_verified', 'completed', 'cancelled', 'failed')",
            name="status",
        ),
    )

    allocation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("allocations.id", ondelete="RESTRICT"), nullable=False
    )
    collector_type: Mapped[str] = mapped_column(Text, nullable=False)
    volunteer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(Text, default="assigned", nullable=False)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class HandoverToken(Base, UUIDPrimaryKeyMixin):
    """Single-use hashed OTP/QR handover verification token (one active per delivery+stage)."""

    __tablename__ = "handover_tokens"
    __table_args__ = (
        CheckConstraint("stage IN ('pickup', 'dropoff')", name="stage"),
        CheckConstraint("attempts >= 0 AND attempts <= 5", name="attempts_cap"),
        Index(
            "uq_handover_tokens_active_delivery_stage",
            "delivery_id",
            "stage",
            unique=True,
            postgresql_where=text("used_at IS NULL"),
        ),
    )

    delivery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("deliveries.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    otp_hmac: Mapped[str] = mapped_column(Text, nullable=False)
    qr_token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class DeliveryEvent(Base, UUIDPrimaryKeyMixin):
    """Append-only event log for delivery progress."""

    __tablename__ = "delivery_events"

    delivery_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("deliveries.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
