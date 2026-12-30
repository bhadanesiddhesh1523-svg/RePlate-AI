# Phase 2 — Neon database and data model

Docs to read: `docs/DATA_MODEL.md`, `docs/STATE_MACHINES.md`, `docs/ARCHITECTURE.md` §6, `docs/adr/0003`, `0004`.

```
Connect FastAPI to Neon PostgreSQL with SQLAlchemy 2.x and Alembic. Use the pooled URL for runtime and the direct URL for migrations. Verify driver and pooler compatibility in the current Neon and driver docs, and report your findings.
Create the schema from docs/DATA_MODEL.md, including idempotency_keys, job_runs, ngo_preferences, consents, handover_tokens, listing_status_history, and app_config. Add foreign keys, unique constraints, indexes, CHECK constraints (including quantity_available >= 0 and pickup_end_at <= declared_last_consumption_at), timestamptz columns, and append-only protection for audit_logs, listing_status_history, and delivery_events.
Add constraint tests. No fake production data. Add a DEMO seed script that refuses to run when APP_ENV=production.
Gate: migrations run from an empty database; tests pass; invariants are enforced at the database level; no secrets committed. Do not start Phase 3.
```
