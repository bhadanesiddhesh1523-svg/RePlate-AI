# ADR-0005: External cron and idempotent jobs

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
Expiry, reservation release, reminders, and escalation must run reliably. In-process schedulers stop when free or sleeping hosts suspend the app, and multiple instances could run the same job twice.

## Decision
An external scheduler (GitHub Actions schedule or host cron) calls POST /internal/jobs/{name} with a secret header. Each job takes a transaction-level advisory lock (pg_try_advisory_xact_lock), records a job_runs row, and is idempotent. Notifications use dedupe keys.

## Consequences
Jobs run independently of app sleep and are safe to retry. Introduces a cron dependency and a secret to protect. Verify the chosen scheduler's cadence limits in Phase 9.
