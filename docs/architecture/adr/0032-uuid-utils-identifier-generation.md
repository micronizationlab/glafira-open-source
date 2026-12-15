# ADR-0032: uuid-utils for UUIDv7 identifiers

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-01 AI Core

## Context and requirements

Core needs sortable unique identifiers for records where UUIDv7 is the selected identifier format. Identifier semantics must remain stable across clients, persistence and migration.

## Decision

**Selected: uuid-utils.** Use uuid-utils as the selected Python UUIDv7 utility. This does not change existing stable-ID contracts or authorize a format migration, dependency addition or implementation.

## Alternatives considered

| Alternative | Decision |
|---|---|
| uuid-utils | Selected by owner |
| Other UUID libraries | Not selected |
| Native runtime UUIDv7 when available | Not selected as the chosen provider for this decision |

## Component and license evidence

- Upstream: https://github.com/aminalaee/uuid-utils
- Exact release/revision: not confirmed
- Direct/transitive license and notices: not confirmed
- Cross-runtime UUIDv7 serialization and monotonicity behavior: evidence required

## Consequences

UUIDv7 is the selected generation direction for the scoped Core identifier use. Existing IDs remain immutable; no re-keying or migration follows from this decision.

## Validation and acceptance criteria

Verify RFC format compliance, collision assumptions, clock rollback behavior, serialization, parsing and cross-runtime interoperability.

## Migration and exit strategy

Persisted identifiers are not regenerated. Any future provider replacement must preserve UUIDv7 wire/storage representation.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact version, provenance, license/notices and cross-runtime evidence remain open.
- Implementation authorization: Not granted.
