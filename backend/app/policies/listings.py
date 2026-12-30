"""Pure listing lifecycle, safety validation, urgency, and fulfilment rules (no I/O)."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal

UrgencyLevel = Literal["open", "tight", "critical", "closed"]
FulfilmentStatus = Literal["unallocated", "partially_allocated", "fully_allocated"]

ALLOWED_LISTING_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"published", "cancelled"}),
    "published": frozenset({"closed", "cancelled", "expired", "incident_review"}),
    "incident_review": frozenset({"published", "closed", "cancelled"}),
    "closed": frozenset(),
    "cancelled": frozenset(),
    "expired": frozenset(),
}

ALLOWED_IMAGE_MIME_TYPES: frozenset[str] = frozenset(
    {"image/jpeg", "image/png", "image/webp"}
)
MAX_FOOD_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGES_PER_LISTING = 5


def ensure_utc(dt: datetime) -> datetime:
    """Normalize a datetime to UTC; treat naive datetimes as UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def can_transition_listing_status(from_status: str, to_status: str) -> bool:
    """Return True if listing lifecycle transition is permitted."""
    return to_status in ALLOWED_LISTING_TRANSITIONS.get(from_status, frozenset())


def validate_listing_deadlines(
    *,
    now: datetime,
    prepared_at: datetime,
    pickup_start_at: datetime,
    pickup_end_at: datetime,
    declared_last_consumption_at: datetime,
    transit_buffer_minutes: int,
) -> tuple[bool, str | None]:
    """Enforce server-side deadline and transit-buffer invariants."""
    now_u = ensure_utc(now)
    prep_u = ensure_utc(prepared_at)
    start_u = ensure_utc(pickup_start_at)
    end_u = ensure_utc(pickup_end_at)
    cons_u = ensure_utc(declared_last_consumption_at)

    if prep_u > now_u + timedelta(minutes=5):
        return False, "Preparation time cannot be in the future."
    if start_u >= end_u:
        return False, "Pickup end time must be after pickup start time."
    if end_u <= now_u:
        return False, "Pickup window must end in the future."
    if end_u + timedelta(minutes=transit_buffer_minutes) > cons_u:
        return (
            False,
            f"Pickup window must end at least {transit_buffer_minutes} minutes "
            "before the declared last-consumption time.",
        )
    return True, None


def is_listing_requestable(
    *,
    lifecycle_status: str,
    pickup_end_at: datetime,
    quantity_available: Decimal,
    now: datetime,
) -> bool:
    """Listing is requestable only if published, before pickup_end_at, and quantity > 0."""
    return (
        lifecycle_status == "published"
        and ensure_utc(now) < ensure_utc(pickup_end_at)
        and quantity_available > Decimal("0")
    )


def compute_fulfilment_status(
    *,
    quantity_total: Decimal,
    quantity_available: Decimal,
) -> FulfilmentStatus:
    """Derive fulfilment status from quantities (ADR-0004; never stored)."""
    if quantity_available <= Decimal("0"):
        return "fully_allocated"
    if quantity_available < quantity_total:
        return "partially_allocated"
    return "unallocated"


def compute_urgency_level(
    *,
    now: datetime,
    pickup_start_at: datetime,
    pickup_end_at: datetime,
    lifecycle_status: str,
) -> UrgencyLevel:
    """Compute RescueClock urgency level on the server so UI and API agree."""
    now_u = ensure_utc(now)
    start_u = ensure_utc(pickup_start_at)
    end_u = ensure_utc(pickup_end_at)
    if lifecycle_status != "published" or now_u >= end_u:
        return "closed"
    remaining = end_u - now_u
    total_window = max(end_u - start_u, timedelta(minutes=1))
    ratio = remaining / total_window
    if ratio <= 0.20 or remaining <= timedelta(minutes=30):
        return "critical"
    if ratio <= 0.50 or remaining <= timedelta(minutes=90):
        return "tight"
    return "open"


def is_diet_compatible(listing_diet: str, accepted_diets: list[str]) -> bool:
    """Return True when NGO has no diet restriction or accepts the listing diet."""
    if not accepted_diets:
        return True
    normalized = {item.strip().lower() for item in accepted_diets if item.strip()}
    return listing_diet.strip().lower() in normalized


def validate_food_image(content_type: str, size_bytes: int) -> tuple[bool, str | None]:
    """Validate food image MIME type and size."""
    if content_type not in ALLOWED_IMAGE_MIME_TYPES:
        return False, "Unsupported image type. Upload JPEG, PNG, or WebP."
    if size_bytes <= 0 or size_bytes > MAX_FOOD_IMAGE_BYTES:
        return False, "Image size must be between 1 byte and 5 MB."
    return True, None
