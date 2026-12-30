# What changed from the original R&D report

The original (`RND_REPORT.md`) is kept untouched. Its safety stance, honesty rules, and phase-gate discipline are carried forward. The following were repaired or added.

| # | Original | Change | Where |
|---|---|---|---|
| 1 | Forest-green / sage / amber palette, Inter or Geist, shadcn defaults | Replaced with the "Dispatch Desk" identity (paper, ink, turmeric, chili; display + mono faces) | `DESIGN.md`, ADR-0009 |
| 2 | Design system arrives in Phase 4 | Added Phase 1B (design foundation) before any feature code | `ROADMAP.md` |
| 3 | Cookie auth across two domains | Same-origin proxy via Next.js rewrites | ADR-0002 |
| 4 | Stored `PARTIALLY_ALLOCATED` / `FULLY_ALLOCATED` listing states | Lifecycle stored; fulfilment derived from quantities | ADR-0004 |
| 5 | OTP hashed with a plain hash | HMAC + expiry + attempt cap + single use; QR uses a random hashed token | `ARCHITECTURE.md` |
| 6 | Scheduled jobs unspecified | External cron → secured, idempotent job endpoints | ADR-0005 |
| 7 | Missing tables | Added idempotency_keys, job_runs, ngo_preferences, consents, handover_tokens, listing_status_history, app_config | `DATA_MODEL.md` |
| 8 | Global roles overlapping org membership | Authorization from membership + org type + admin flag | `ARCHITECTURE.md` |
| 9 | One 65 KB file | Short `AGENTS.md` + focused docs | repo layout |
| 10 | Matching without feasibility | Hard feasibility filter (travel time vs. window) | `ARCHITECTURE.md` |
| 11 | No FE/BE type sync | OpenAPI → TypeScript generation in CI | `ARCHITECTURE.md` |
| 12 | i18n only for AI | UI i18n (en/hi/mr) from Phase 1 | ADR-0007 |
| 13 | No portfolio layer | `/demo` mode, case study page, ADRs | `ROADMAP.md` |
| 14 | Request/accept/allocation ambiguity | Requests are non-binding interest; **accept performs the atomic allocation** | ADR-0003, `STATE_MACHINES.md` |
| 15 | Reservation vs. listing expiry mixed | Reservation expiry modelled separately (`reservation_expires_at`) | `STATE_MACHINES.md` |
