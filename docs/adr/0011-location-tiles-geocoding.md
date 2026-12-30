# ADR-0011: OpenStreetMap tiles, Nominatim geocoding policy, and Haversine distance

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
Phase 7 requires address capture with optional coordinates and consent, coarse public discovery (~1 km), distance-based filtering/matching, and a map UI with a list fallback (`docs/ADR-0008`, `docs/ARCHITECTURE.md` §7–8).

## Verified External Policies (checked 2026-12-24)
1. **OpenStreetMap Standard Tile Usage Policy (`operations.osmfoundation.org/policies/tiles/`):**
   - Must use `https://tile.openstreetmap.org/{z}/{x}/{y}.png` with visible `© OpenStreetMap contributors` attribution.
   - Web pages must not enforce a `Referrer-Policy` that strips the `Referer` header, and must not send `Cache-Control: no-cache` / bulk-download tiles.
   - Best-effort availability with no SLA; high-volume production traffic must move to a commercial or self-hosted tile provider.
2. **Nominatim Usage Policy (`operations.osmfoundation.org/policies/nominatim/`):**
   - Absolute limit of **1 request/second** across the application; **no search-as-you-type autocomplete** and **no bulk geocoding**.
   - Must send a unique identifying `User-Agent` header and cache results locally.
3. **PostGIS availability:**
   - Not confirmed in the current local/Neon PostgreSQL configuration (`ADR-0008` requires confirming PostGIS before relying on it).

## Decision
- **Map tiles:** Use Leaflet with OpenStreetMap standard tiles (`https://tile.openstreetmap.org/{z}/{x}/{y}.png`) by default, configurable via `NEXT_PUBLIC_MAP_TILE_URL`, paired with a mandatory **list view fallback** and visible OSM attribution.
- **Geocoding:** Optional backend-only Nominatim lookup triggered only on explicit user button click (never autocomplete), throttled to ≤1 req/s, cached in-process, sending a configurable `GEOCODING_USER_AGENT`, and disabled cleanly when `GEOCODING_PROVIDER` is unset (manual coordinates and address entry always work).
- **Distance queries:** Use a tested **Haversine** formula in Python policies and SQL (`6371.0` km Earth radius) over `public_lat`/`public_lon` for public discovery and `lat`/`lon` for server-side feasibility. Include a `check_postgis_available` probe so PostGIS can be adopted later only if explicitly confirmed.

## Consequences
- Zero vendor lock-in and zero API key required for MVP maps/geocoding.
- Discovery and matching continue working offline or if OSM/Nominatim rate-limits or blocks requests.
- High-volume production deployment should configure a dedicated tile/geocoding provider via env vars before scaling.
