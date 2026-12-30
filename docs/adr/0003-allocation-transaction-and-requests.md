# ADR-0003: Atomic allocation on accept; requests are non-binding

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
Several NGOs may want the same listing, and food is time-limited. Over-allocation or double booking would break trust. Reserving quantity at request time would let slow or idle NGOs block others.

## Decision
A request expresses interest and reserves nothing. Accepting a request performs the allocation in one transaction: look up the idempotency key, SELECT the listing FOR UPDATE, check lifecycle, deadline, organization status, and available quantity, insert the allocation, decrement quantity_available, update the request, and write the audit record. The database also enforces quantity_available >= 0 with a CHECK constraint. Allocations carry reservation_expires_at; expiry restores quantity.

## Consequences
Over-allocation is impossible even under concurrency. A donor must act on requests, so stalled requests are handled by escalation (Phase 9). Concurrency tests (50 parallel accepts) are mandatory. An auto-accept policy is a possible later enhancement.
