"""Optional backend geocoding service honoring Nominatim usage policy (ADR-0011)."""

import time
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

import requests

from app.core.config import Settings
from app.core.errors import AppError
from app.policies.location import round_coarse_coord

_MAX_GEOCODE_CACHE_ENTRIES = 500
_GEOCODE_CACHE: OrderedDict[str, tuple[float, float, str]] = OrderedDict()
_GEOCODE_LOCK = Lock()
_LAST_REQUEST_MONOTONIC: float = 0.0


@dataclass(frozen=True)
class GeocodeResult:
    geocoding_configured: bool
    lat: float | None
    lon: float | None
    public_lat: float | None
    public_lon: float | None
    display_name: str | None


def geocode_address(*, query: str, settings: Settings) -> GeocodeResult:
    """Geocode an address on explicit user action (<= 1 req/s, bounded cache, optional)."""
    global _LAST_REQUEST_MONOTONIC
    normalized = " ".join(query.strip().split())
    if not normalized or settings.GEOCODING_PROVIDER.strip().lower() != "nominatim":
        return GeocodeResult(
            geocoding_configured=False,
            lat=None,
            lon=None,
            public_lat=None,
            public_lon=None,
            display_name=None,
        )

    cache_key = normalized.lower()
    with _GEOCODE_LOCK:
        cached = _GEOCODE_CACHE.get(cache_key)
        if cached is not None:
            _GEOCODE_CACHE.move_to_end(cache_key)
            lat, lon, display_name = cached
            return GeocodeResult(
                geocoding_configured=True,
                lat=lat,
                lon=lon,
                public_lat=round_coarse_coord(lat),
                public_lon=round_coarse_coord(lon),
                display_name=display_name,
            )

        elapsed = time.monotonic() - _LAST_REQUEST_MONOTONIC
        wait_seconds = 1.0 - elapsed if elapsed < 1.0 else 0.0
        _LAST_REQUEST_MONOTONIC = time.monotonic() + wait_seconds

    if wait_seconds > 0:
        time.sleep(wait_seconds)

    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": normalized, "format": "jsonv2", "limit": "1"},
            headers={"User-Agent": settings.GEOCODING_USER_AGENT},
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise AppError(
            code="GEOCODING_UPSTREAM_ERROR",
            message="Geocoding service is temporarily unavailable. Enter coordinates manually.",
            status_code=502,
        ) from exc

    if not isinstance(data, list) or not data:
        return GeocodeResult(
            geocoding_configured=True,
            lat=None,
            lon=None,
            public_lat=None,
            public_lon=None,
            display_name=None,
        )

    item = data[0]
    try:
        lat = float(item["lat"])
        lon = float(item["lon"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError(
            code="GEOCODING_UPSTREAM_ERROR",
            message="Geocoding provider returned an invalid response.",
            status_code=502,
        ) from exc
    display_name = str(item.get("display_name") or normalized)
    with _GEOCODE_LOCK:
        _GEOCODE_CACHE[cache_key] = (lat, lon, display_name)
        _GEOCODE_CACHE.move_to_end(cache_key)
        while len(_GEOCODE_CACHE) > _MAX_GEOCODE_CACHE_ENTRIES:
            _GEOCODE_CACHE.popitem(last=False)
    return GeocodeResult(
        geocoding_configured=True,
        lat=lat,
        lon=lon,
        public_lat=round_coarse_coord(lat),
        public_lon=round_coarse_coord(lon),
        display_name=display_name,
    )
