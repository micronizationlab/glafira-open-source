# WS-08 — Data & Backup: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 08 — Data & Backup
- **Package range:** 08.01–08.11
- **Scope:** Databases, migrations, file storage, backup manifests, encryption, retention, integrity and restore.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0008](../../architecture/adr/README.md), [ADR-0010](../../architecture/adr/README.md), [ADR-0011](../../architecture/adr/README.md), [ADR-0015](../../architecture/adr/README.md), [ADR-0028](../../architecture/adr/README.md), [GLF-BLK-042-sqlite-postgres-migration-mapping-rollback](../../architecture/adr/drafts/GLF-BLK-042-sqlite-postgres-migration-mapping-rollback.md), [GLF-BLK-047-backup-restore-drill-first](../../architecture/adr/drafts/GLF-BLK-047-backup-restore-drill-first.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-005](../BLOCK_REGISTRY.md) | SQLite | **REGISTERED** | 0010, 0011, 0015 |
| [GLF-BLK-006](../BLOCK_REGISTRY.md) | PostgreSQL | **REGISTERED** | 0010, 0015, 0001 |
| [GLF-BLK-007](../BLOCK_REGISTRY.md) | Redis | **REGISTERED** | 0001, 0012, 0015 |
| [GLF-BLK-035](../BLOCK_REGISTRY.md) | Encrypted Core Lite backup archive | **REGISTERED** | 0028, 0008 |
| [GLF-BLK-039](../BLOCK_REGISTRY.md) | Atomic pending-record replacement helper | **REGISTERED** | 0023, repository |

## Open requirements — NEEDS_ADR

| Block | Requirement | Status | ADR / boundary |
|---|---|---|---|
| [GLF-BLK-042](../BLOCK_REGISTRY.md) | SQLite → PostgreSQL data and identity migration requirement | **NEEDS_ADR** | Draft ADR-042; migration tool/provider not selected |
| [GLF-BLK-047](../BLOCK_REGISTRY.md) | Backup / restore adapter selection requirement | **NEEDS_ADR** | Draft ADR-047; backup engine/destination not selected |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-041](../BLOCK_REGISTRY.md) | restic | **CANDIDATE** |
| [GLF-CAN-042](../BLOCK_REGISTRY.md) | Kopia | **CANDIDATE** |
| [GLF-CAN-043](../BLOCK_REGISTRY.md) | BorgBackup | **CANDIDATE** |
| [GLF-CAN-044](../BLOCK_REGISTRY.md) | MinIO | **CANDIDATE** |
| [GLF-CAN-077](../BLOCK_REGISTRY.md) | platformdirs | **CANDIDATE** |
| [GLF-CAN-091](../BLOCK_REGISTRY.md) | Valkey | **CANDIDATE** |

## Ownership and boundaries

Backup is distinct from synchronization. PostgreSQL target and SQLite current role are recorded; this sheet does not authorize migration or backup-tool adoption.

## Change-control rules

- Candidate status remains **CANDIDATE** until a controlling ADR explicitly selects the capability; no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until the corresponding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means selected by an accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

