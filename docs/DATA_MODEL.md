# DATA_MODEL.md — RescueBite AI

Last updated: 2026-12-21 · Revise relationships carefully before writing migrations.

## Conventions
UUID primary keys · `timestamptz` everywhere (UTC) · `created_at`/`updated_at` on mutable tables · enums as `text` + CHECK (easier migrations) · money-free · soft-delete only where stated · never store binary data · no raw secrets (hashes/HMACs only).

## Identity and access
| Table | Key columns | Constraints / notes |
|---|---|---|
| `users` | id, email, display_name, avatar_url, preferred_language (en/hi/mr), status (active/suspended/deletion_requested), is_platform_admin, last_login_at | `email` unique |
| `auth_accounts` | id, user_id, provider, provider_subject | UNIQUE(provider, provider_subject) |
| `refresh_sessions` | id, user_id, token_hash, family_id, expires_at, revoked_at, rotated_from_id | `token_hash` unique; index family_id |
| `consents` | id, user_id, consent_type (terms/privacy/location/donor_declaration), version, granted_at, revoked_at | |

## Organizations
| Table | Key columns | Constraints / notes |
|---|---|---|
| `organizations` | id, type (donor/ngo), donor_kind (restaurant/hotel/canteen/caterer/event), legal_name, display_name, address_line, city, state, postal_code, lat, lon, public_lat, public_lon, contact_phone, verification_status (draft/submitted/approved/rejected/suspended), verified_at, verified_by | `public_*` = coordinates rounded to ~1 km; `contact_phone` restricted |
| `organization_members` | id, organization_id, user_id, membership_role (owner/manager/staff), active | UNIQUE(organization_id, user_id) |
| `organization_documents` | id, organization_id, document_type, storage_key, content_type, size_bytes, review_status, reviewed_by, reviewed_at, review_note | private storage |
| `ngo_preferences` | organization_id (PK), accepted_diets[], accepted_categories[], max_daily_capacity, capacity_unit, service_radius_km, operating_hours (jsonb), has_cold_storage, has_transport | |
| `volunteer_profiles` | user_id (PK), availability (jsonb), service_radius_km, coarse_lat, coarse_lon, has_vehicle, verification_status (pending/approved/rejected/suspended) | |

## Listings
| Table | Key columns | Constraints / notes |
|---|---|---|
| `food_listings` | id, ticket_code, donor_org_id, created_by, title, description, category, diet_type, quantity_total, quantity_available, unit, prepared_at, declared_last_consumption_at, pickup_start_at, pickup_end_at, storage_notes, lifecycle_status (draft/published/closed/cancelled/expired/incident_review), published_at, closed_at, row_version | `ticket_code` unique; CHECK quantity_total > 0; CHECK 0 ≤ quantity_available ≤ quantity_total; CHECK pickup_start_at < pickup_end_at; CHECK pickup_end_at ≤ declared_last_consumption_at |
| `food_safety_records` | id, listing_id, food_source, preparation_at, last_consumption_at, allergens[], allergens_known, storage_condition, handling_declaration, is_packaged, package_label_notes, declaration_accepted_at, declared_by, review_flags (jsonb) | UNIQUE(listing_id) |
| `food_images` | id, listing_id, storage_key, content_type, size_bytes, ai_draft_metadata (jsonb) | metadata never a safety claim |
| `listing_status_history` | id, listing_id, from_status, to_status, actor_id, reason, created_at | append-only |

## Requests and allocations
| Table | Key columns | Constraints / notes |
|---|---|---|
| `donation_requests` | id, listing_id, ngo_org_id, requested_by, requested_quantity, status (pending/accepted/rejected/cancelled/expired), message, decided_by, decided_at | one pending request per (listing, ngo) via partial unique index; non-binding |
| `allocations` | id, listing_id, ngo_org_id, request_id, quantity, status (reserved/confirmed/collected/distributed/released/expired), reservation_expires_at, reserved_at, confirmed_at, collected_at, distributed_at, released_at, release_reason | UNIQUE(request_id); CHECK quantity > 0 |

## Delivery
| Table | Key columns | Constraints / notes |
|---|---|---|
| `deliveries` | id, allocation_id, collector_type (volunteer/ngo_staff/donor_delivery), volunteer_id (nullable), status, assigned_at, accepted_at, failed_reason | |
| `handover_tokens` | id, delivery_id, stage (pickup/dropoff), otp_hmac, qr_token_hash, expires_at, attempts, used_at | UNIQUE(delivery_id, stage) for active token |
| `delivery_events` | id, delivery_id, event_type, actor_id, lat, lon (optional, consented), note, created_at | append-only |

## Operations
| Table | Key columns | Constraints / notes |
|---|---|---|
| `notifications` | id, user_id, type, payload (jsonb), dedupe_key, read_at, delivery_state | UNIQUE(user_id, dedupe_key) |
| `incidents` | id, listing_id, delivery_id, reporter_id, category, description, status (open/reviewing/resolved/dismissed), resolved_by, resolved_at, resolution_note | |
| `audit_logs` | id, actor_id, entity_type, entity_id, action, before (jsonb), after (jsonb), request_id, created_at | **append-only**: block UPDATE/DELETE with a trigger or revoked privileges |
| `demand_history` | id, ngo_org_id, category, requested_quantity, served_quantity, unit, requested_at | |
| `ai_interaction_logs` | id, user_id, feature, model_id, latency_ms, status, prompt_tokens, completion_tokens, created_at | no full prompts by default |
| `idempotency_keys` | id, user_id, endpoint, key, request_hash, response_status, response_body (jsonb), created_at, expires_at | UNIQUE(user_id, endpoint, key) |
| `job_runs` | id, job_name, started_at, finished_at, status, processed_count, error | |
| `app_config` | key (PK), value (jsonb), version, updated_by, updated_at | scoring weights, urgency policy, buffers, TTLs |

## Invariants
1. `quantity_available ≥ 0` always.
2. `quantity_total = quantity_available + Σ active allocation quantity` (active = reserved, confirmed, collected, distributed).
3. A listing is requestable only if `lifecycle_status = published`, `now < pickup_end_at`, and `quantity_available > 0`.
4. Only approved organizations use restricted donor/NGO workflows.
5. Users access org records only through active membership.
6. Every state transition is explicit, authorized, and audited.
7. UTC storage with timezone; display in `Asia/Kolkata`.
8. The declared deadline is donor-declared data, never an AI-generated estimate.
9. `audit_logs`, `listing_status_history`, and `delivery_events` are append-only.

## Indexes (initial)
`food_listings (lifecycle_status, pickup_end_at) WHERE lifecycle_status='published'` · `food_listings (donor_org_id)` · `donation_requests (listing_id, status)` · `allocations (listing_id, status)` · `allocations (reservation_expires_at) WHERE status='reserved'` · `organizations (public_lat, public_lon)` · `notifications (user_id, read_at)` · `audit_logs (entity_type, entity_id, created_at)`.

## Data retention and deletion
Retention periods for location data, logs, and verification documents are to be decided with legal review (placeholders in `SAFETY_AND_COMPLIANCE.md`). Provide an account-deletion request pathway; deleting a user must not break audit integrity (anonymize actor references instead of deleting audit rows).
