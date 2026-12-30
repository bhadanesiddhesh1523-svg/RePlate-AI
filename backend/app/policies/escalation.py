"""Pure escalation, alternate-NGO, forecasting, and invariant rules (no I/O)."""

import math
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

MIN_FORECAST_HISTORY_DAYS = 14

DEFAULT_ESCALATION_POLICY: dict[str, int] = {
    "stalled_request_minutes": 20,
    "unclaimed_urgent_minutes": 45,
    "stalled_delivery_minutes": 20,
    "reminder_window_minutes": 60,
    "max_alternate_ngos": 3,
}

TERMINAL_LISTING_STATUSES: frozenset[str] = frozenset({"closed", "cancelled", "expired"})

ALLOWED_INCIDENT_TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"reviewing", "resolved", "dismissed"}),
    "reviewing": frozenset({"resolved", "dismissed"}),
    "resolved": frozenset(),
    "dismissed": frozenset(),
}

ALLOWED_CONFIG_KEYS: frozenset[str] = frozenset(
    {"escalation_policy", "scoring_weights", "urgency_policy", "buffers_and_ttls"}
)


def can_transition_incident_status(from_status: str, to_status: str) -> bool:
    """Return True if incident transition is permitted per STATE_MACHINES.md §7."""
    return to_status in ALLOWED_INCIDENT_TRANSITIONS.get(from_status, frozenset())


def is_listing_reopenable(lifecycle_status: str) -> bool:
    """Closed, cancelled, and expired listings must never reopen."""
    return lifecycle_status not in TERMINAL_LISTING_STATUSES


def merge_escalation_policy(raw: dict[str, object] | None) -> dict[str, int]:
    """Validate and merge admin-configured escalation thresholds with safe bounds."""
    merged = dict(DEFAULT_ESCALATION_POLICY)
    if not raw:
        return merged
    for key in DEFAULT_ESCALATION_POLICY:
        val = raw.get(key)
        if isinstance(val, int) and not isinstance(val, bool) and 1 <= val <= 1440:
            merged[key] = val
    return merged


def check_quantity_invariant(
    *,
    quantity_total: Decimal,
    quantity_available: Decimal,
    active_allocated_sum: Decimal,
) -> bool:
    """Verify quantity_total == quantity_available + SUM(active allocations)."""
    return (
        quantity_available >= Decimal("0")
        and active_allocated_sum >= Decimal("0")
        and quantity_total == quantity_available + active_allocated_sum
    )


@dataclass(frozen=True)
class ForecastBaselineResult:
    status: str
    coverage_days: int
    required_days: int
    predicted_next_day_qty: float | None
    mae: float | None
    rmse: float | None
    uncertainty_note: str
    evaluation_plan: str


def evaluate_demand_forecast(daily_totals: list[float]) -> ForecastBaselineResult:
    """Return 'insufficient_data' until >= 14 clean daily totals exist (AI_GUARDRAILS.md §9)."""
    eval_plan = (
        "Chronological 80/20 train-test split comparing 7-day moving average against "
        "7-day seasonal naive baseline using MAE and RMSE."
    )
    coverage = len(daily_totals)
    if coverage < MIN_FORECAST_HISTORY_DAYS:
        return ForecastBaselineResult(
            status="insufficient_data",
            coverage_days=coverage,
            required_days=MIN_FORECAST_HISTORY_DAYS,
            predicted_next_day_qty=None,
            mae=None,
            rmse=None,
            uncertainty_note=(
                f"Only {coverage} of {MIN_FORECAST_HISTORY_DAYS} distinct daily observations "
                "available; forecast withheld to avoid misleading estimates."
            ),
            evaluation_plan=eval_plan,
        )

    split_idx = max(7, int(coverage * 0.8))
    train = daily_totals[:split_idx]
    test = daily_totals[split_idx:]
    errors: list[float] = []
    history = list(train)
    for actual in test:
        window = history[-7:]
        pred = sum(window) / len(window)
        errors.append(actual - pred)
        history.append(actual)

    mae = round(sum(abs(e) for e in errors) / len(errors), 3) if errors else None
    rmse = round(math.sqrt(sum(e * e for e in errors) / len(errors)), 3) if errors else None
    recent_window = daily_totals[-7:]
    next_pred = round(sum(recent_window) / len(recent_window), 2)
    return ForecastBaselineResult(
        status="baseline_available",
        coverage_days=coverage,
        required_days=MIN_FORECAST_HISTORY_DAYS,
        predicted_next_day_qty=next_pred,
        mae=mae,
        rmse=rmse,
        uncertainty_note=(
            f"7-day moving-average baseline across {coverage} days; pilot missingness or "
            "event spikes can exceed historical MAE."
        ),
        evaluation_plan=eval_plan,
    )


def utc_minutes_elapsed(since: datetime, now: datetime) -> float:
    return max(0.0, (now - since).total_seconds() / 60.0)
