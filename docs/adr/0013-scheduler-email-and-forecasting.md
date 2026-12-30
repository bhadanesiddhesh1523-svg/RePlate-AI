# ADR-0013: External cron scheduler, email fallback, and demand forecasting policy

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
Phase 9 requires scheduled execution of the six jobs in `docs/ARCHITECTURE.md` §10, non-spamming notifications (`ADR-0005`), verified analytics (`PRODUCT.md` §8), and conservative demand forecasting (`AI_GUARDRAILS.md` §9).

## Decision
1. **External scheduler (`ADR-0005`):**
   - Expose `POST /api/v1/internal/jobs/{name}` (excluded from public OpenAPI docs) authenticated via constant-time comparison of `X-Cron-Secret` against `CRON_SECRET`.
   - Provide `.github/workflows/cron.yml` (5-minute cadence for `expire_listings`, `expire_reservations`, `send_reminders`; 10-minute for `escalate_stalled`; daily for `purge_expired_tokens` and `check_invariants`). Any host cron (Render, Fly, Railway, Cloud Scheduler) can call the identical endpoint.
   - Each job acquires a deterministic transaction-level `pg_try_advisory_xact_lock` inside PostgreSQL and writes a `job_runs` row (`running` -> `succeeded` / `skipped` / `failed`).
2. **Email & notifications:**
   - In-app `notifications` rows are always created idempotently via `(user_id, dedupe_key)` uniqueness so repeated escalations never spam.
   - Transactional email delivery is optional and driven by `EMAIL_PROVIDER_API_KEY`; when unset, notifications record `delivery_state = "in_app_only"` and the UI displays an honest unconfigured state.
3. **Demand forecasting & anomaly signals (`AI_GUARDRAILS.md` §9):**
   - Report `posted`, `requested`, `allocated`, `collected`, and `distributed` as separate verified DB totals—never merged or relabeled as "meals".
   - Until at least `MIN_FORECAST_HISTORY_DAYS = 14` distinct daily records exist in `demand_history`, return `status = "insufficient_data"` alongside descriptive statistics, coverage count, uncertainty disclosure, and the moving-average/seasonal-naive MAE/RMSE evaluation plan.
   - Any anomaly signal (quantity invariant mismatch or sudden failure/expiry spike) creates an `open` `Incident` item for admin review only; it never automatically suspends organizations or reopens closed listings.

## Consequences
- Scheduled jobs remain safe against sleeping containers and overlapping triggers.
- No fake forecast accuracy or impact numbers are ever surfaced before sufficient clean history exists.
