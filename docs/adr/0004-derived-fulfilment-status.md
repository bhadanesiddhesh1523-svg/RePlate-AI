# ADR-0004: Store listing lifecycle; derive fulfilment

- **Status:** Accepted
- **Date:** 2026-12-21

## Context
The original model stored PARTIALLY_ALLOCATED and FULLY_ALLOCATED alongside lifecycle states. Those values can drift from the real quantities.

## Decision
Store only lifecycle (draft, published, closed, cancelled, expired, incident_review). Compute unallocated, partially allocated, and fully allocated from quantity_total, quantity_available, and active allocations.

## Consequences
A single source of truth for quantities and fewer inconsistent states. Queries and API responses compute the derived value; indexes target lifecycle and deadlines.
