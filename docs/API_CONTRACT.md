# API_CONTRACT.md — RescueBite AI

Last updated: 2026-12-21 · Base path `/api/v1`. FastAPI generates the OpenAPI schema; the frontend types are generated from it. Authorization lives in backend dependencies, never only in the UI.

## Conventions
- **Auth:** HttpOnly cookie session; state-changing requests send `X-CSRF-Token`.
- **Idempotency:** `Idempotency-Key` header is required on request-create, accept, confirm, release, and delivery verification calls. Replays return the stored response.
- **Pagination:** cursor-based (`?cursor=&limit=`), default limit 20, max 100.
- **Time:** ISO 8601 UTC. Responses that show deadlines include `server_time`.
- **Errors:**
```json
{ "error": { "code": "LISTING_NOT_REQUESTABLE", "message": "Plain-language message", "details": {}, "request_id": "..." } }
```
Use stable machine-readable `code` values; never leak stack traces or other users' data.
- **Role projections:** the same resource returns different fields per role (e.g., exact address only after acceptance).

## Roles
`Public` · `User` (authenticated) · `DonorStaff` · `NgoStaff` · `Volunteer` · `Admin`.

## Endpoints
| Method | Path | Roles | Purpose |
|---|---|---|---|
| GET | `/health`, `/ready` | Public | Liveness, readiness |
| POST | `/auth/google` | Public | Verify Google credential, start session |
| POST | `/auth/refresh` | Cookie | Rotate refresh token |
| POST | `/auth/logout` | User | Revoke session |
| GET/PATCH | `/me` | User | Profile, language |
| POST | `/me/consents` | User | Record consent |
| POST | `/me/deletion-request` | User | Request account deletion |
| POST | `/organizations` | User | Create organization |
| GET | `/organizations/me` | User | My organizations |
| GET/PATCH | `/organizations/{id}` | Members, Admin | View/update |
| POST | `/organizations/{id}/members` | Owner, Admin | Invite/add member |
| POST | `/organizations/{id}/verification-documents` | Owner/Manager | Start signed document upload |
| POST | `/organizations/{id}/submit-verification` | Owner/Manager | Submit for review |
| POST | `/donations` | DonorStaff | Create draft listing |
| GET | `/donations` | NgoStaff, DonorStaff, Admin | Browse/filter (role projection) |
| GET | `/donations/{id}` | Role-scoped | Details |
| PATCH | `/donations/{id}` | DonorStaff | Edit permitted fields (draft; limited when published) |
| POST | `/donations/{id}/publish` | DonorStaff | Publish after validation |
| POST | `/donations/{id}/close` · `/cancel` | DonorStaff, Admin | Close/cancel |
| POST | `/donations/{id}/images` | DonorStaff | Start signed image upload |
| POST | `/donations/{id}/requests` | NgoStaff | Express interest (non-binding) |
| GET | `/requests` | DonorStaff, NgoStaff | Requests for my listings / my requests |
| POST | `/requests/{id}/accept` | DonorStaff, Admin | **Atomic allocation** |
| POST | `/requests/{id}/decline` | DonorStaff, Admin | Decline with reason |
| POST | `/requests/{id}/cancel` | NgoStaff | Withdraw |
| GET | `/allocations` | Org members | List |
| POST | `/allocations/{id}/confirm` | NgoStaff | Commit to pickup plan |
| POST | `/allocations/{id}/release` | NGO, Donor, Admin | Release/cancel reservation |
| GET | `/matching/recommendations` | NgoStaff, DonorStaff | Ranked candidates with factor breakdown |
| POST | `/deliveries` | NgoStaff, Admin | Create delivery for a confirmed allocation |
| GET | `/deliveries` | Parties, Volunteer, Admin | List |
| POST | `/deliveries/{id}/assign` · `/reassign` | NgoStaff, Admin | Assign/reassign volunteer |
| POST | `/deliveries/{id}/accept` · `/arrive` · `/in-transit` | Volunteer | Progress |
| GET | `/deliveries/{id}/handover-token?stage=` | DonorStaff (pickup), NgoStaff (dropoff) | Issue stub |
| POST | `/deliveries/{id}/verify-pickup` · `/verify-dropoff` | Volunteer | Submit code/QR |
| POST | `/deliveries/{id}/cancel` | Parties, Admin | Cancel with reason |
| GET/PUT | `/volunteers/me` | Volunteer/User | Profile, availability |
| GET | `/volunteers/tasks` | Volunteer | Assigned tasks |
| GET | `/notifications` · POST `/notifications/{id}/read` | User | Inbox |
| POST | `/incidents` | Any participant | Report a safety/handling concern |
| POST | `/ai/listing-assist` · `/ai/chat` · `/ai/explain-match` | DonorStaff / User / NgoStaff | AI assistance (see `AI_GUARDRAILS.md`) |
| GET | `/analytics/impact` | Role-scoped, Admin | Verified metrics |
| GET | `/admin/review-queue` | Admin | Verification/moderation queue |
| POST | `/admin/organizations/{id}/approve` · `/reject` · `/suspend` | Admin | Verification decisions |
| POST | `/admin/volunteers/{id}/approve` · `/reject` | Admin | Volunteer vetting |
| GET | `/admin/audit-logs` · `/admin/incidents` | Admin | Review |
| PATCH | `/admin/incidents/{id}` | Admin | Resolve/dismiss |
| GET/PUT | `/admin/config/{key}` | Admin | Scoring weights, urgency policy, buffers, TTLs |
| POST | `/internal/jobs/{name}` | Cron secret | Run scheduled job (excluded from public docs) |

## Rate limits (initial)
Auth 10/min/IP · AI 20/min/user · uploads 10/min/user · OTP 5 attempts per token · general 120/min/user. Return `429` with `Retry-After`.

## Security checks every endpoint must pass
Authentication · role and membership authorization · object-level ownership (no IDOR) · schema validation with explicit allowlisted fields (no mass assignment) · valid state transition · audit record for critical actions.
