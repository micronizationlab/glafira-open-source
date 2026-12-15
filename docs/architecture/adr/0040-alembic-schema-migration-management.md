# ADR-0040: Alembic for schema migration management

- **Status:** Proposed — owner selection recorded 2026-12-15; compatibility and evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-08 Data & Backup

## Context and requirements

Mother Core schema evolution requires explicit, reviewable schema revision history. Schema migration management is distinct from the owner-selected project-owned SQLite-to-PostgreSQL data migration/import runner in GLF-BLK-042.

## Decision

**Selected: Alembic.** Use Alembic as the selected schema migration management tool for the applicable SQLAlchemy-backed schema lifecycle. It does not replace GLF-BLK-042, does not authorize schema changes or migration execution, and does not establish a dual-writer or data cutover path.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Alembic | Selected by owner for schema migration management |
| yoyo-migrations | Not selected |
| Project-owned GLF-BLK-042 runner | Remains selected for SQLite-to-PostgreSQL data migration semantics; separate capability |

## Component and license evidence

- Upstream: https://github.com/sqlalchemy/alembic
- Exact release/revision: not confirmed
- License metadata: MIT; exact release/transitive licenses and notices require verification
- SQLAlchemy version compatibility and PostgreSQL dialect behavior: evidence required

## Consequences

Schema revision history must be deterministic, reviewed and tied to an explicit database schema version. Alembic is not a general data migration/import executor and cannot change Core authority boundaries.

## Validation and acceptance criteria

Verify upgrade/downgrade behavior, offline SQL generation, transaction semantics, concurrent migration locking, PostgreSQL compatibility, migration graph consistency and backup/restore interaction.

## Migration and exit strategy

Migration scripts remain versioned and reversible where safe. Irreversible operations require explicit owner-approved recovery plans. Replacement must preserve schema history and revision identity.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact version, provenance, license/notices and dialect compatibility remain open.
- Implementation authorization: Not granted.
