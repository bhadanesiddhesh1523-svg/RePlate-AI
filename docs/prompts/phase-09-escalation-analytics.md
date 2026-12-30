# Phase 9 — Rescue escalation, jobs, analytics

Docs to read: `docs/ARCHITECTURE.md` §10–11, `docs/PRODUCT.md` §8, `docs/AI_GUARDRAILS.md` §9, `docs/adr/0005`.

```
Implement the jobs in docs/ARCHITECTURE.md §10 as secured endpoints called by an external scheduler. Each job is idempotent, uses pg_try_advisory_xact_lock inside a transaction, and records a job_runs row. Build configurable escalation rules, alternate-NGO suggestions, and a nightly invariant check. Build verified analytics that keep posted, requested, allocated, collected, and distributed separate.
Start demand analysis with descriptive statistics; show "insufficient data" for forecasting until enough clean history exists, and record the evaluation plan. Any anomaly signal creates an admin review item only.
Tests: job idempotency, repeated-notification suppression via dedupe keys, closed listings never reopen.
Gate: escalation does not spam users; analytics derive from verified database events; forecasts disclose coverage and uncertainty. Do not start Phase 10.
```
