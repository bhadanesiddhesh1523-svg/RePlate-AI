"""Pure coarse-location, Haversine distance, and matching feasibility rules (no I/O)."""

import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.policies.listings import ensure_utc, is_diet_compatible, is_listing_requestable

EARTH_RADIUS_KM = 6371.0
DEFAULT_CITY_SPEED_KMH = 20.0


def round_coarse_coord(value: float) -> float:
    """Round latitude/longitude to 2 decimals (~1.1 km) for public discovery (ADR-0008)."""
    return round(value, 2)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(EARTH_RADIUS_KM * c, 3)


def estimate_travel_minutes(
    distance_km: float | None, avg_speed_kmh: float = DEFAULT_CITY_SPEED_KMH
) -> int:
    """Conservative urban travel-time estimate in minutes."""
    if distance_km is None or distance_km <= 0:
        return 0
    return max(5, math.ceil((distance_km / avg_speed_kmh) * 60.0))


def passes_matching_feasibility(
    *,
    now: datetime,
    lifecycle_status: str,
    pickup_end_at: datetime,
    declared_last_consumption_at: datetime,
    quantity_available: Decimal,
    donor_approved: bool,
    ngo_approved: bool,
    listing_diet: str,
    ngo_accepted_diets: list[str],
    handling_declaration: bool,
    prep_buffer_minutes: int,
    transit_buffer_minutes: int,
    distance_km: float | None = None,
    ngo_service_radius_km: float | None = None,
) -> tuple[bool, str | None]:
    """Deterministic hard feasibility filter per docs/ARCHITECTURE.md §7."""
    now_u = ensure_utc(now)
    end_u = ensure_utc(pickup_end_at)
    cons_u = ensure_utc(declared_last_consumption_at)

    if not donor_approved or not ngo_approved:
        return False, "Both donor and NGO organizations must be approved."
    if not handling_declaration:
        return False, "Mandatory donor handling declaration is missing."
    if not is_listing_requestable(
        lifecycle_status=lifecycle_status,
        pickup_end_at=end_u,
        quantity_available=quantity_available,
        now=now_u,
    ):
        return False, "Listing is not currently requestable."
    if not is_diet_compatible(listing_diet, ngo_accepted_diets):
        return False, "Diet type is not accepted by the NGO."
    if (
        distance_km is not None
        and ngo_service_radius_km is not None
        and distance_km > ngo_service_radius_km
    ):
        return False, "Listing exceeds NGO service radius."

    est_travel_min = estimate_travel_minutes(distance_km)
    if now_u + timedelta(minutes=prep_buffer_minutes + est_travel_min) > end_u:
        return False, "Insufficient time remaining for pickup preparation and travel."
    if end_u + timedelta(minutes=transit_buffer_minutes) > cons_u:
        return False, "Pickup window plus transit buffer exceeds declared last-consumption time."
    return True, None


def compute_match_breakdown(
    *,
    now: datetime,
    pickup_start_at: datetime,
    pickup_end_at: datetime,
    quantity_available: Decimal,
    ngo_max_daily_capacity: Decimal,
    distance_km: float | None,
    ngo_service_radius_km: float,
    accepted_diets: list[str],
    accepted_categories: list[str],
    listing_diet: str,
    listing_category: str,
) -> dict[str, float]:
    """Compute experimental multi-factor match score breakdown (ADVISORY ONLY, human accepts)."""
    now_u = ensure_utc(now)
    start_u = ensure_utc(pickup_start_at)
    end_u = ensure_utc(pickup_end_at)
    total_window = max((end_u - start_u).total_seconds(), 60.0)
    remaining = max(0.0, (end_u - now_u).total_seconds())
    urgency = max(0.0, min(1.0, 1.0 - (remaining / total_window)))

    if distance_km is None or ngo_service_radius_km <= 0:
        distance_score = 0.5
    else:
        distance_score = max(0.0, min(1.0, 1.0 - (distance_km / ngo_service_radius_km)))

    avail_f = float(quantity_available)
    cap_f = float(ngo_max_daily_capacity) if ngo_max_daily_capacity > 0 else avail_f
    quantity_fit = min(cap_f, avail_f) / avail_f if avail_f > 0 else 0.0

    diet_ok = 1.0 if is_diet_compatible(listing_diet, accepted_diets) else 0.0
    cat_ok = (
        1.0
        if (
            not accepted_categories
            or listing_category.strip().lower()
            in {c.strip().lower() for c in accepted_categories}
        )
        else 0.5
    )
    compatibility = (diet_ok + cat_ok) / 2.0
    capacity = min(1.0, cap_f / max(avail_f, 1.0))

    total = (
        0.30 * urgency
        + 0.25 * distance_score
        + 0.20 * quantity_fit
        + 0.15 * compatibility
        + 0.10 * capacity
    )
    return {
        "urgency": round(urgency, 3),
        "distance": round(distance_score, 3),
        "quantity_fit": round(quantity_fit, 3),
        "compatibility": round(compatibility, 3),
        "capacity": round(capacity, 3),
        "total": round(total, 3),
    }


def utc_now() -> datetime:
    return datetime.now(UTC)
