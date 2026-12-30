# ADR-0008: Coarse public location, exact after acceptance

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
Pickup and organization addresses are privacy-sensitive. Discovery needs approximate distance, not exact addresses.

## Decision
Public discovery uses coordinates rounded to about 1 km. Exact address and coordinates are revealed only to users with an accepted request or assignment. MVP distance uses a tested Haversine query; PostGIS is adopted only if confirmed available in the Neon project.

## Consequences
Reduced privacy risk with acceptable discovery quality. Distance estimates for public views are approximate; feasibility checks use the more accurate values server-side.
