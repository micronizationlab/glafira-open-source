# WS-08 — Data & Backup: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 08 — Data & Backup
- **Package range:** 08.01–08.11
- **Scope:** Databases, migrations, file storage, backup manifests, encryption, retention, integrity and restore.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0008](../../architecture/adr/README.md), [ADR-0010](../../architecture/adr/README.md), [ADR-0011](../../architecture/adr/README.md), [ADR-0015](../../architecture/adr/README.md), [ADR-0028](../../architecture/adr/README.md), [ADR-050](../../architecture/adr/drafts/GLF-BLK-050-migration-tool-selection.md), [ADR-051](../../architecture/adr/drafts/GLF-BLK-051-backup-engine-selection.md), [GLF-BLK-042-sqlite-postgres-migration-mapping-rollback](../../architecture/adr/drafts/GLF-BLK-042-sqlite-postgres-migration-mapping-rollback.md), [GLF-BLK-047-backup-restore-drill-first](../../architecture/adr/drafts/GLF-BLK-047-backup-restore-drill-first.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-005](../BLOCK_REGISTRY.md) | SQLite | **REGISTERED** | 0010, 0011, 0015 |
| [GLF-BLK-006](../BLOCK_REGISTRY.md) | PostgreSQL | **REGISTERED** | 0010, 0015, 0001 |
| [GLF-BLK-007](../BLOCK_REGISTRY.md) | Redis | **REGISTERED** | 0001, 0012, 0015 |
| [GLF-BLK-035](../BLOCK_REGISTRY.md) | Encrypted Core Lite backup archive | **REGISTERED** | 0028, 0008 |
| [GLF-BLK-039](../BLOCK_REGISTRY.md) | Atomic pending-record replacement helper | **REGISTERED** | 0023, repository |
| [GLF-BLK-042](../BLOCK_REGISTRY.md) | Project-owned idempotent SQLite → PostgreSQL migration runner | **REGISTERED** | ADR-050 (owner-selected approach); mapping/rollback gates remain |
| [GLF-BLK-047](../BLOCK_REGISTRY.md) | restic backup/restore engine | **REGISTERED** | ADR-051 (owner-selected engine); restore/key/destination gates remain |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-041](../BLOCK_REGISTRY.md) | restic | **CANDIDATE** (catalogue record; engine selected for GLF-BLK-047 by ADR-051) |
| [GLF-CAN-042](../BLOCK_REGISTRY.md) | Kopia | **CANDIDATE** |
| [GLF-CAN-043](../BLOCK_REGISTRY.md) | BorgBackup | **CANDIDATE** |
| [GLF-CAN-044](../BLOCK_REGISTRY.md) | MinIO | **CANDIDATE** |
| [GLF-CAN-077](../BLOCK_REGISTRY.md) | platformdirs | **CANDIDATE** |
| [GLF-CAN-091](../BLOCK_REGISTRY.md) | Valkey | **CANDIDATE** |

## Ownership and boundaries

Backup remains distinct from synchronization. The owner-selected migration approach (project-owned idempotent runner) and backup engine (restic) are registered; this sheet does not authorize executing a migration, installing dependencies, configuring production backups or production use.

## Change-control rules

- Candidate inventory remains a catalogue of alternatives; restic is owner-selected for GLF-BLK-047 by ADR-051, while other alternatives are rejected or unselected as recorded there.
- **NEEDS_ADR** remains unresolved while no owner-selected option exists in a merged controlling ADR; a draft alone does not promote it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.ner-selected in a merged controlling ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- The project-owned idempotent runner and restic are selected by ADR-050/051. Backup destination, exact restic version, key custody, retention and migration execution remain undecided or gated.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
