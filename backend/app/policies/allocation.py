"""Pure request and allocation transition & quantity rules (no I/O)."""

from decimal import Decimal

ALLOWED_REQUEST_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({"accepted", "rejected", "cancelled", "expired"}),
    "accepted": frozenset(),
    "rejected": frozenset(),
    "cancelled": frozenset(),
    "expired": frozenset(),
}

ALLOWED_ALLOCATION_TRANSITIONS: dict[str, frozenset[str]] = {
    "reserved": frozenset({"confirmed", "released", "expired"}),
    "confirmed": frozenset({"collected", "released"}),
    "collected": frozenset({"distributed"}),
    "distributed": frozenset(),
    "released": frozenset(),
    "expired": frozenset(),
}

ACTIVE_ALLOCATION_STATUSES: frozenset[str] = frozenset(
    {"reserved", "confirmed", "collected", "distributed"}
)


def can_transition_request(from_status: str, to_status: str) -> bool:
    return to_status in ALLOWED_REQUEST_TRANSITIONS.get(from_status, frozenset())


def can_transition_allocation(from_status: str, to_status: str) -> bool:
    return to_status in ALLOWED_ALLOCATION_TRANSITIONS.get(from_status, frozenset())


def compute_grant_quantity(
    *,
    requested_quantity: Decimal,
    quantity_available: Decimal,
    override_quantity: Decimal | None = None,
) -> Decimal:
    """Compute bounded grant quantity for atomic allocation (supports partial grant)."""
    target = override_quantity if override_quantity is not None else requested_quantity
    if target <= Decimal("0") or quantity_available <= Decimal("0"):
        return Decimal("0")
    return min(target, requested_quantity, quantity_available)
