# Phase 5 — Organization onboarding and role dashboards

Docs to read: `docs/PRODUCT.md`, `docs/DESIGN.md` §7, `docs/STATE_MACHINES.md` §5–6, `docs/API_CONTRACT.md`.

```
Build organization creation/profile, membership, verification document upload (signed upload, allowlisted types, size limits), verification status display, and the admin review queue with audit records. Build the Donor, NGO, Volunteer, and Admin dashboards. Each leads with a "Needs action now" queue sorted by RescueClock, followed by a slim QuantityLedger strip. No KPI-card walls and no decorative charts. Where an endpoint is not built yet, show a written empty state, never invented records. Choose and record the email provider if needed for notifications.
Enforce authorization on the backend.
Gate: unverified NGOs cannot request; each role sees only permitted navigation and data; admin approvals are audited. Do not start Phase 6.
```
