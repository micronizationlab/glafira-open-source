# WS-08 — Data & Backup: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 08 — Data & Backup
- **Package range:** 08.01–08.13
- **Scope:** Databases, migrations, file storage, backup manifests, encryption, retention, integrity and restore.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0008](../../architecture/adr/README.md), [ADR-0010](../../architecture/adr/README.md), [ADR-0011](../../architecture/adr/README.md), [ADR-0015](../../architecture/adr/README.md), [ADR-0028](../../architecture/adr/README.md), [ADR-050](../../architecture/adr/drafts/GLF-BLK-050-migration-tool-selection.md), [ADR-051](../../architecture/adr/drafts/GLF-BLK-051-backup-engine-selection.md), [GLF-BLK-042-sqlite-postgres-migration-mapping-rollback](../../architecture/adr/drafts/GLF-BLK-042-sqlite-postgres-migration-mapping-rollback.md), [GLF-BLK-047-backup-restore-drill-first](../../architecture/adr/drafts/GLF-BLK-047-backup-restore-drill-first.md), [ADR-0040–0041](../../architecture/adr/README.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-005](../BLOCK_REGISTRY.md) | SQLite — client-local/harness persistence only | **REGISTERED** | 0011 (dev/test harness); client cache/outbox contract |
| [GLF-BLK-006](../BLOCK_REGISTRY.md) | PostgreSQL — authoritative Mother Core persistence | **REGISTERED** | 0010, 0001 |
| [GLF-BLK-007](../BLOCK_REGISTRY.md) | Redis | **REGISTERED** | 0001, 0012, 0015 |
| [GLF-BLK-035](../BLOCK_REGISTRY.md) | Encrypted backup archive / protected data set | **REGISTERED** | 0028, 0008; scope is not Core Lite authority |
| [GLF-BLK-039](../BLOCK_REGISTRY.md) | Atomic pending-record replacement helper | **REGISTERED** | 0023, repository |
| [GLF-BLK-042](../BLOCK_REGISTRY.md) | Project-owned idempotent SQLite → PostgreSQL migration runner | **REGISTERED** | ADR-050 (owner-selected approach); mapping/rollback gates remain |
| [GLF-BLK-047](../BLOCK_REGISTRY.md) | restic backup/restore engine | **REGISTERED** | ADR-051 (owner-selected engine); restore/key/destination gates remain |
| [GLF-BLK-063](../BLOCK_REGISTRY.md) | Alembic schema migration management | **REGISTERED** | 0040 |
| [GLF-BLK-064](../BLOCK_REGISTRY.md) | platformdirs per-user path resolution | **REGISTERED** | 0041 |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-041](../BLOCK_REGISTRY.md) | restic | **CANDIDATE** (catalogue record; engine selected for GLF-BLK-047 by ADR-051) |
| [GLF-CAN-042](../BLOCK_REGISTRY.md) | Kopia | **CANDIDATE** |
| [GLF-CAN-043](../BLOCK_REGISTRY.md) | BorgBackup | **CANDIDATE** |
| [GLF-CAN-044](../BLOCK_REGISTRY.md) | MinIO | **CANDIDATE** |
| [GLF-CAN-077](../BLOCK_REGISTRY.md) | platformdirs | **CANDIDATE — selected family; exact artifact evidence pending** |
| [GLF-CAN-148](../BLOCK_REGISTRY.md) | Alembic | **CANDIDATE — selected family; exact artifact evidence pending** |
| [GLF-CAN-091](../BLOCK_REGISTRY.md) | Valkey | **CANDIDATE** |

## Ownership and boundaries

Backup remains distinct from synchronization. Mother Core/PostgreSQL is the authoritative shared-data boundary; client-local SQLite and Core Lite harness data are non-authoritative. The owner-selected migration approach (project-owned idempotent runner) and backup engine (restic) are registered; this sheet does not authorize executing a migration, installing dependencies, configuring production backups or production use.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- The project-owned idempotent runner and restic are selected by ADR-050/051. Alembic is selected only for applicable SQLAlchemy-backed schema migration management; it does not replace GLF-BLK-042 or authorize migration execution. platformdirs is selected only for per-user path resolution. The owner selected local disk plus offsite media, and owner key plus offline escrow. Exact restic version, retention, restore evidence and migration execution remain gated.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
