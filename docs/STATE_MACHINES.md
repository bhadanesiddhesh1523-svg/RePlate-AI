# STATE_MACHINES.md — RescueBite AI

Last updated: 2026-12-21 · Only the transitions below are allowed. Every transition is authorized in the service layer, validated by a pure function in `policies/`, and audited.

## 1. Listing lifecycle (stored)
States: `DRAFT`, `PUBLISHED`, `CLOSED`, `CANCELLED`, `EXPIRED`, `INCIDENT_REVIEW`. Terminal: `CLOSED`, `CANCELLED`, `EXPIRED`.

| From → To | Who | Guard |
|---|---|---|
| DRAFT → PUBLISHED | Donor staff | Donor org approved; declarations complete; pickup window in the future; `pickup_end_at ≤ declared deadline`; deadline minus buffer valid |
| DRAFT → CANCELLED | Donor staff | — (discard) |
| PUBLISHED → CLOSED | Donor staff or system | Donor closes manually, or all allocations are terminal and at least one was collected |
| PUBLISHED → CANCELLED | Donor staff or admin | No collected allocations; active allocations are released and NGOs notified |
| PUBLISHED → EXPIRED | System | `now ≥ pickup_end_at` and all allocations are terminal and none was collected |
| PUBLISHED → INCIDENT_REVIEW | Any participant (via incident) or admin | Freezes new requests and allocations |
| INCIDENT_REVIEW → PUBLISHED | Admin | Resolved as safe and `now < pickup_end_at` |
| INCIDENT_REVIEW → CANCELLED / CLOSED | Admin | Resolution recorded |

**Requestability** = `PUBLISHED` ∧ `now < pickup_end_at` ∧ `quantity_available > 0`. After `pickup_end_at`, unallocated quantity can no longer be requested, but the listing stays `PUBLISHED` while active allocations resolve.

**Derived fulfilment (never stored):** `UNALLOCATED` (allocated = 0), `PARTIALLY_ALLOCATED` (0 < allocated < total), `FULLY_ALLOCATED` (`quantity_available = 0`, allocations active). Computed from quantities.

## 2. Request (non-binding interest)
`PENDING → ACCEPTED | REJECTED | CANCELLED | EXPIRED`
| Transition | Who | Guard |
|---|---|---|
| create (PENDING) | NGO staff | Listing requestable; NGO approved; diet compatible; one pending request per (listing, NGO) |
| PENDING → ACCEPTED | Donor staff or admin | Atomic allocation succeeds (see `ARCHITECTURE.md` §6) |
| PENDING → REJECTED | Donor staff or admin | Reason recorded |
| PENDING → CANCELLED | NGO staff | — |
| PENDING → EXPIRED | System | Listing no longer requestable |

## 3. Allocation (time-boxed reservation)
`RESERVED → CONFIRMED → COLLECTED → DISTRIBUTED`; exits `RELEASED`, `EXPIRED`.
| Transition | Who | Guard |
|---|---|---|
| (create) RESERVED | System on accept | `reservation_expires_at` set (config TTL, capped by pickup end) |
| RESERVED → CONFIRMED | NGO staff | NGO commits to a pickup plan before reservation expiry |
| RESERVED → EXPIRED | System | Not confirmed in time; quantity restored; escalate |
| RESERVED/CONFIRMED → RELEASED | NGO, donor, or admin | Reason required; quantity restored |
| CONFIRMED → COLLECTED | System | Pickup verified on the delivery |
| COLLECTED → DISTRIBUTED | NGO staff | Recipient confirmation (optional step; metric shown only if present) |
Reservation expiry is independent of listing expiry.

## 4. Delivery
`ASSIGNED → ACCEPTED_BY_VOLUNTEER → PICKUP_ARRIVED → PICKUP_VERIFIED → IN_TRANSIT → DROPOFF_VERIFIED → COMPLETED`; exits `CANCELLED`, `FAILED`; `REASSIGNED` is an event that returns the delivery to `ASSIGNED` with a new volunteer.
| Transition | Who | Guard |
|---|---|---|
| ASSIGNED | NGO staff or admin | Volunteer approved and available; allocation CONFIRMED |
| → ACCEPTED_BY_VOLUNTEER | Volunteer | Assigned volunteer only |
| → PICKUP_ARRIVED | Volunteer | — |
| → PICKUP_VERIFIED | Volunteer | Valid pickup token (shown to donor org); within window; attempts < 5; single use |
| → IN_TRANSIT | Volunteer | — |
| → DROPOFF_VERIFIED | Volunteer | Valid drop-off token (shown to NGO); not expired; attempts < 5; single use |
| → COMPLETED | System | Drop-off verified; allocation updated |
| → CANCELLED | NGO, donor, or admin | Reason; allocation handling per rules |
| → FAILED | System or admin | No-show or window missed; triggers escalation |

## 5. Organization verification
`DRAFT → SUBMITTED → APPROVED | REJECTED`; `APPROVED → SUSPENDED`; `REJECTED/SUSPENDED → SUBMITTED` (resubmit). Admin only for approve/reject/suspend; each audited with reviewer and note.

## 6. Volunteer verification
`PENDING → APPROVED | REJECTED`; `APPROVED → SUSPENDED`. Admin only.

## 7. Incident
`OPEN → REVIEWING → RESOLVED | DISMISSED`. Creating an incident on a listing moves it to `INCIDENT_REVIEW`. Admin resolves with a recorded outcome.

## Testing requirement
Property-style tests must prove that every disallowed transition is rejected and every allowed transition produces an audit record.
