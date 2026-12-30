"""Optional backend geocoding service honoring Nominatim usage policy (ADR-0011)."""

import time
from dataclasses import dataclass

import requests

from app.core.config import Settings
from app.policies.location import round_coarse_coord

_GEOCODE_CACHE: dict[str, tuple[float, float, str]] = {}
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
    """Geocode an address on explicit user action (<= 1 req/s, cached, optional)."""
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
    if cache_key in _GEOCODE_CACHE:
        lat, lon, display_name = _GEOCODE_CACHE[cache_key]
        return GeocodeResult(
            geocoding_configured=True,
            lat=lat,
            lon=lon,
            public_lat=round_coarse_coord(lat),
            public_lon=round_coarse_coord(lon),
            display_name=display_name,
        )

    elapsed = time.monotonic() - _LAST_REQUEST_MONOTONIC
    if elapsed < 1.0:
        time.sleep(1.0 - elapsed)

    _LAST_REQUEST_MONOTONIC = time.monotonic()
    resp = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": normalized, "format": "jsonv2", "limit": "1"},
        headers={"User-Agent": settings.GEOCODING_USER_AGENT},
        timeout=5,
    )
    resp.raise_for_status()
    data = resp.json()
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
    lat = float(item["lat"])
    lon = float(item["lon"])
    display_name = str(item.get("display_name") or normalized)
    _GEOCODE_CACHE[cache_key] = (lat, lon, display_name)
    return GeocodeResult(
        geocoding_configured=True,
        lat=lat,
        lon=lon,
        public_lat=round_coarse_coord(lat),
        public_lon=round_coarse_coord(lon),
        display_name=display_name,
    )
