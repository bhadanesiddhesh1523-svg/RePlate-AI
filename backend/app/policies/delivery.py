"""Pure delivery state machine and handover verification rules (no I/O)."""

ALLOWED_DELIVERY_TRANSITIONS: dict[str, frozenset[str]] = {
    "assigned": frozenset({"accepted_by_volunteer", "cancelled", "failed"}),
    "accepted_by_volunteer": frozenset({"pickup_arrived", "cancelled", "failed"}),
    "pickup_arrived": frozenset({"pickup_verified", "cancelled", "failed"}),
    "pickup_verified": frozenset({"in_transit", "cancelled", "failed"}),
    "in_transit": frozenset({"dropoff_verified", "cancelled", "failed"}),
    "dropoff_verified": frozenset({"completed"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
    "failed": frozenset(),
}

REASSIGNABLE_DELIVERY_STATUSES: frozenset[str] = frozenset(
    {"assigned", "accepted_by_volunteer"}
)

MAX_OTP_ATTEMPTS = 5
HANDOVER_TOKEN_TTL_MINUTES = 15


def can_transition_delivery(from_status: str, to_status: str) -> bool:
    """Return True if delivery transition is permitted per STATE_MACHINES.md §4."""
    return to_status in ALLOWED_DELIVERY_TRANSITIONS.get(from_status, frozenset())


def can_reassign_delivery(status: str) -> bool:
    """Allow volunteer reassignment before physical pickup arrival."""
    return status in REASSIGNABLE_DELIVERY_STATUSES
