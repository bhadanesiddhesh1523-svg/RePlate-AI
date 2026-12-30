# Phase 6 — Donation and allocation core

Docs to read: `docs/ARCHITECTURE.md` §6–7, §12, `docs/STATE_MACHINES.md` §1–3, `docs/SAFETY_AND_COMPLIANCE.md`, `docs/TESTING.md` §2, `docs/adr/0003`, `0004`.

```
Implement donor listing create/edit/publish/close as a multi-step form with save-draft; structured food details and safety declarations stored separately and shown clearly; image upload via the chosen object storage (compare cost and access controls, record the choice); browse/filter; NGO requests (non-binding, no reservation); donor/admin accept and decline; partial allocation; release; reservation expiry; cancellation.
Allocation must follow docs/ARCHITECTURE.md §6 exactly: one transaction, SELECT ... FOR UPDATE, Idempotency-Key, audit records. The listing stores lifecycle only; fulfilment is derived.
Validate on the server that pickup_end_at plus the transit buffer is not later than declared_last_consumption_at. Expired or closed listings are not requestable.
Tests: unit, integration, authorization, and the 50-way concurrency test from docs/TESTING.md §2.
Gate: full donor-to-NGO flow passes; quantity never negative; invariant holds; replayed Idempotency-Key creates no second allocation. Do not start Phase 7.
```
