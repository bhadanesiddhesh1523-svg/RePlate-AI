# TESTING.md — RescueBite AI

Last updated: 2026-12-21

## 1. Pyramid
1. **Unit:** policies (transitions, eligibility, scoring, urgency), validators, services.
2. **Integration:** FastAPI + test database (Postgres service or Neon branch), repositories.
3. **Concurrency/transactions:** allocation, release, expiry.
4. **API:** authorization matrix and schema validation.
5. **Frontend:** component and form tests.
6. **End-to-end (Playwright):** donor → NGO → volunteer → admin.
7. **Security:** role bypass, IDOR, token expiry/rotation/reuse, CSRF, CORS, upload validation, rate limits.
8. **Design QA:** screenshots at 375/768/1280, axe-core, contrast script, banned-list audit.
9. **Manual usability:** 5–10 representative users (convenience sample).

## 2. Allocation concurrency spec
- Seed a listing with quantity 100 and 50 pending requests of quantity 10 from distinct NGOs.
- Fire 50 concurrent `accept` calls with `asyncio.gather` (and repeat with random delays).
- **Must hold:** `quantity_available ≥ 0`; `Σ active allocations ≤ quantity_total`; `quantity_total = quantity_available + Σ active allocations`; exactly 10 accepts succeed, the rest fail with a stable error code.
- Replaying the same `Idempotency-Key` returns the stored response and creates no second allocation.
- Release and reservation-expiry restore quantity exactly once, even when run concurrently.

## 3. State-machine tests
For each machine in `STATE_MACHINES.md`: every allowed transition succeeds for the permitted actor and writes an audit record; every other transition is rejected.

## 4. MVP acceptance criteria
- Donor can create, update, publish, and close a donation.
- Listing contains required structured information and donor declarations.
- Approved NGO can discover eligible donations and request a quantity.
- Concurrent accepts cannot allocate more than the available quantity.
- Donor/admin can accept or decline requests per workflow.
- Verified volunteer can be assigned and complete pickup/drop-off.
- OTP/QR verification never exposes raw secrets; tokens are single-use and expire.
- Every critical transition records actor and timestamp.
- Expired or closed listings are not requestable.
- Users cannot access another organization's private records.
- Core workflow works when Groq is unavailable.

## 5. Security checklist
IDOR on every `/{id}` route · mass assignment · CSRF on cookie-authenticated mutations · CORS allowlist · refresh-token reuse detection · upload MIME/size/content checks · SQL injection · rate limits · secrets absent from repo and logs · exact address never exposed pre-acceptance.

## 6. UAT checklists
**Donor:** sign in → create org → wait for approval → create listing with declarations → publish → see request → accept partial quantity → see pickup stub → confirm handover → view history.
**NGO:** sign in → org approved → browse/filter → see match reasons → request quantity → confirm reservation in time → assign volunteer → show drop-off stub → confirm receipt.
**Volunteer:** sign in → profile approved → set availability → receive task → accept → see address only after assignment → verify pickup → verify drop-off.
**Admin:** review queue → approve/reject org with note → view audit log → handle incident → edit scoring weights → check dashboards use only verified metrics.
**Cross-cutting:** language switch (en/hi/mr) on every screen · keyboard-only run · 375 px mobile run · Groq disabled run · expired listing cannot be requested.

## 7. Metrics collected during pilot-style testing
Listing completion rate and time · field-correction rate · publish→first request · share accepted before deadline · allocated vs. collected · pickup failures/cancellations · request→pickup time · verification completion · incidents · task success. Report distinct counts for posted, requested, allocated, collected, distributed.
