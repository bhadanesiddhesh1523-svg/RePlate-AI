# Phase 7 — Location, volunteers, pickup and delivery

Docs to read: `docs/ARCHITECTURE.md` §7–9, `docs/STATE_MACHINES.md` §4, `docs/DESIGN.md` (HandoverStub), `docs/adr/0008`.

```
Add address capture with optional coordinates and consent. Public discovery uses coordinates rounded to about 1 km; the exact address is revealed only after an accepted request or assignment. Implement a tested Haversine distance query (check PostGIS support in this Neon project first and use it only if confirmed). Add the feasibility hard filter to matching.
Build volunteer profile and availability, assignment and reassignment, and the delivery state machine with cancellation and failure handling. Handover: OTP stored as HMAC with expiry, 5-attempt cap, and single use; QR carries a random 128-bit token stored hashed. Pickup stub is shown to the donor, drop-off stub to the NGO, and the volunteer submits. Build the HandoverStub flow and a map UI with a list fallback, using a tile source whose usage policy you have verified. Record the geocoding provider choice.
Gate: invalid transitions are rejected; OTP secrets are never logged or returned after issue; location access is role-restricted; tests pass. Do not start Phase 8.
```
