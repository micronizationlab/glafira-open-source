# ADR-0034: taskito for Workflow task scheduling

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-04 Workflow

## Context and requirements

Workflow scheduling must remain subordinate to Mother Core authority and the durable operation journal. Scheduling is not proof that an operation was accepted, executed or acknowledged.

## Decision

**Selected: taskito.** The owner selected taskito for the scoped workflow/task scheduling capability. The canonical upstream repository and exact artifact are not yet verified. This ADR does not select a second durable operation store or alter GLF-BLK-021 semantics.

## Alternatives considered

| Alternative | Decision |
|---|---|
| taskito | Selected by owner; artifact provenance pending |
| Huey | Not selected |
| pulse-queue | Not selected |
| Project durable operation journal | Remains authoritative; not replaced |

## Component and license evidence

- Canonical upstream: not verified
- Exact version/revision: not verified
- License/notices: not verified
- Scheduling guarantees, persistence, concurrency and platform support: evidence required

## Consequences

Task scheduling is an execution convenience only. Stable operation IDs, idempotency, durable ACKs, tombstones, retries and reconciliation remain defined by the Core operation journal.

## Validation and acceptance criteria

Before implementation, verify maintenance, license, restart behavior, duplicate scheduling, cancellation, clock behavior, bounded resource use and interaction with idempotent Core operations.

## Migration and exit strategy

A scheduler can be replaced without changing operation identity or accepted-operation history. Reconciliation remains Core-owned.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: canonical upstream, artifact, license and behavioral evidence remain open.
- Implementation authorization: Not granted.
