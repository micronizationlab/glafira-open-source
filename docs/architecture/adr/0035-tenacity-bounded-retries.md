# ADR-0035: Tenacity for bounded transient retries

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-04 Workflow

## Context and requirements

Transient retry behavior must be bounded, observable and restricted to operations whose idempotency contract permits replay. Retry policy must never duplicate accepted side effects or bypass Core authorization.

## Decision

**Selected: Tenacity.** Use Tenacity as the selected retry utility for scoped transient/idempotent operations. Retry budgets, deadlines, cancellation and idempotency remain explicit application contracts. No dependency or implementation is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Tenacity | Selected by owner |
| Ad hoc unbounded retry loops | Rejected |
| Huey / pulse-queue | Not selected; separate candidate category |

## Component and license evidence

- Upstream: https://github.com/jd/tenacity
- Exact release/revision: not confirmed
- License/notices: catalogue metadata indicates Apache-2.0; exact release confirmation pending
- Async cancellation, exception filters and retry observability: evidence required

## Consequences

Retries must be limited to transient failures and idempotent operations. Non-idempotent operations require explicit reconciliation, not blind replay.

## Validation and acceptance criteria

Verify bounded attempts/deadlines, jitter policy, cancellation, exception allowlists, no retry on authorization/validation failures, idempotency-key preservation and structured retry telemetry.

## Migration and exit strategy

Retry configuration remains explicit and replaceable; changing the library must not change retry eligibility or operation semantics.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact release, provenance, license/notices and cancellation behavior remain open.
- Implementation authorization: Not granted.
