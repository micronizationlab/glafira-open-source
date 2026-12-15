# ADR draft — GLF-BLK-047 Backup and restore engine selection

- Status: Proposed — restic selected in ADR-051; restore, key and destination evidence gates remain
- Date: 2026-12-15
- Related: ADR-0008, ADR-0010, ADR-0015; GLF-BLK-035

> Requirements draft. The owner selected restic in ADR-051; restore requirements and a representative drill remain mandatory before operational adoption.

## Context and requirements

Project needs portable encrypted backups, retention, integrity validation, consistent PostgreSQL snapshots and restore across local and central data. ADR-0008 specifies local-first destinations, 14 automatic daily snapshots, 3–5 manual snapshots, storage governor and periodic test restores. File existence is not proof of recoverability.

## Decision

The owner selected **restic** as the file/repository backup engine in ADR-051. Restore outcomes and a tool-neutral drill remain mandatory; selection does not establish database consistency or authorize production use.

### Restore contract

Define RPO/RTO and owner-visible recovery for complete host loss, corrupted database, accidental deletion, ransomware/tampering, lost encryption key, partial snapshot, unavailable secondary destination and migration rollback. Specify required keys, owner/operator actions and acceptable loss per class.

### Restore drill

1. Create a consistent SQLite/PostgreSQL snapshot with write coordination.
2. Verify encryption, manifest, checksums, schema metadata and key separation.
3. Restore into an isolated clean environment, never over source first.
4. Validate owner/device metadata, operation IDs/ACKs/tombstones, memory provenance/version/deletion, chat ciphertext metadata and referential integrity.
5. Prove private keys/session tokens are not embedded; key recovery is separate and owner-controlled.
6. Measure restore duration, throughput, disk headroom and RPO/RTO; inject interrupted/corrupt archive cases.
7. Document promotion to authority and split-brain prevention.

### Engine gate

restic is the selected file/repository engine. The restore drill must still prove database-consistent SQLite/PostgreSQL snapshots, integrity, key recovery, retention and coordinated restore. Native PostgreSQL snapshot/export remains a consistency prerequisite, not a competing selected engine; Kopia and Borg are rejected. Destination and key custody are selected in the Owner decision section below.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| Tool-neutral restore drill first | Requirements grounded in actual recovery | Needs representative environment |
| restic/Kopia/Borg | Encrypted/deduplicated file backup candidates | Must prove DB consistency, keys, retention and restore |
| Native DB backup + file adapter | Database-aware | Coordinated multi-mechanism workflow |
| MinIO/object storage | S3-compatible destination | Not a complete backup engine |

## Required evidence before engine choice

Successful isolated restore; corrupted archive, wrong key, missing chunk, interrupted restore, schema mismatch, destination unavailable, key-loss and split-brain tests. Record measured RPO/RTO. Catalogue says restic BSD-2-Clause, but exact release, provenance, transitive notices and other candidates' licenses are not confirmed.

## Рекомендация (не решение)

Зафиксированный выбор владельца — **restic** (ADR-051). Kopia, Borg и комбинированный native-PostgreSQL-plus-file-backup workflow отклонены. Требуются согласованные DB snapshots/exports, изолированный restore drill, проверка целостности, key recovery, retention и измерение RPO/RTO. Destination и key custody выбраны: отдельный локальный диск + offsite media; ключ владельца + offline escrow. Exact version и production schedule остаются открытыми.

## Component and license evidence

Все перечисленные компоненты — кандидаты, не утверждённые зависимости. Точные версии, ревизии, editions, прямые/транзитивные лицензии, notices и platform compatibility — **не подтверждено**. Root LICENSE публикует Apache-2.0; аудит лицензий зависимостей и notices остаётся в работе и должен быть завершён отдельно.

## Consequences

### Positive

Сначала фиксируются инварианты и проверяемые требования, затем сравниваются готовые решения; снижается риск преждевременной зависимости от неподходящего стека.

### Negative / trade-offs

Исследование и доказательства предшествуют выбору инструмента и могут отложить интеграцию.

### Security and privacy

Fail closed, least privilege, отсутствие секретов в логах и запрет неявного расширения полномочий.

### Accessibility and platform behavior

Пользовательские и операторские состояния должны быть объяснимы и доступны; ошибки не должны предлагать небезопасный обход.

### Performance, resource use, and cost

Численные утверждения принимаются только по воспроизводимым измерениям на целевых ОС/оборудовании.

## Validation and acceptance criteria

Критерии и тесты, перечисленные выше, остаются обязательными evidence gates после owner decision и до operational adoption.

## Migration and exit strategy

Сохранять versioned contracts и обратимый путь; замена компонента не должна менять authority, данные или гарантии безопасности. Rollback должен учитывать уже принятые операции и не терять подтверждённые записи.

## Approval

- Owner decision: Recorded 2026-12-15 in the Owner decision section; exact release pin and operational evidence remain open.
- Decision date: Not assigned.
- Conditions: owner review; no implementation authorization.

## Governance boundary

Unnumbered working Draft ADR only. No code, dependencies, manifests, workflows, RRS or WS13–WS16 changes. Voice remains frozen. No production-readiness claim.


## Backup inventory and recovery classes

The backup plan must distinguish database-consistent snapshots, filesystem/blob payloads, configuration, manifests and separately controlled encryption keys. A backup set is recoverable only when all required parts and metadata are available and cryptographically verified. A copied database file taken during an active write transaction is not accepted as a consistent snapshot.

For each recovery class document: protected data; snapshot consistency boundary; RPO/RTO target; retention tier; encryption/key custody; destination failure behavior; restore order; integrity checks; owner/operator action; maximum acceptable data loss. At minimum test full host loss, database corruption, accidental deletion, malicious/tampered archive, partial archive, unavailable secondary destination, lost recovery material, schema mismatch and migration rollback.

## Key and secret separation

- Backup encryption keys and owner recovery keys are distinct security objects with separate custody and rotation.
- A backup archive must not contain private device keys, session tokens, passwords, active challenges or plaintext recovery secrets.
- A database restore without the separately controlled key material must remain unavailable rather than downgrade to plaintext.
- Key-loss is a separately tested recovery class; no email or support bypass is implied by this ADR.
- Record key identifiers and algorithm/version metadata, never secret values, in manifests and audit events.

## Restore validation matrix

| Failure injection | Required outcome |
|---|---|
| Wrong key / missing key | Restore aborts before promotion; no plaintext fallback |
| Truncated archive / missing chunk | Integrity failure; source remains untouched |
| Interrupted restore | Resume from verified checkpoint or restart cleanly; no partial promotion |
| Schema mismatch | Restore into isolated staging; explicit compatible migration required |
| Corrupted database page / failed integrity check | Quarantine restored copy; do not promote |
| Secondary destination unavailable | Report degraded protection; do not claim backup success |
| Host loss | Restore documented authority data and prove single-writer activation |
| Lost recovery material | Follow owner-approved recovery policy; no operator bypass |
| Snapshot during concurrent writes | Snapshot must be transaction-consistent or rejected |
| Revoked device present in snapshot | Revocation remains effective after restore |

## Drill evidence and promotion gate

Every drill records: source snapshot ID; tool-neutral manifest version; data volume and record counts; encryption/key identifiers; checksum/integrity results; schema version; restore environment; elapsed time by phase; peak disk usage; measured RPO/RTO; failed/injected cases; owner/device/permission state; operation IDs/ACKs/tombstones; memory provenance/deletion; audit continuity; promotion/rollback decision. Keep a sanitized evidence bundle without secrets.

A successful file extraction is not a successful recovery. Promotion requires database integrity, owner isolation, revocation preservation, operation-log reconciliation and an explicit single-authority fence. Test restores occur in isolated clean environments and never overwrite the source as the first step.

## Decision boundary

restic is selected as the backup engine by ADR-051. The destination (separate local disk plus offsite media), key custody (owner-held key plus offline escrow), and retention policy (14 daily, 3–5 manual, weekly/monthly tiering) are selected in the Owner decision section. Exact implementation details and production schedule remain unapproved. The same drill workload and failure matrix remain mandatory; ADR-0008 retention requirements are inputs, not proof of implementation. This draft remains Proposed; no code, dependency or production-readiness authorization is implied.


## Destination, key custody, retention and restic version options — owner decision recorded below

The backup engine is fixed as **restic** by ADR-051. This section compares repository destination, custody, retention and release-pinning options only. It does not select a cloud provider, secret manager, schedule or restic release.

### Destination options

| Option | Topology | Advantages | Risks / evidence needed |
|---|---|---|---|
| A — Separate local repository (owner-selected component) | Separate local disk/volume, not the live data volume | Simple, low latency, no external service dependency | Must be paired with the selected offsite media copy to avoid same-site loss |
| B — Local + offsite media (owner-selected) | Local repository plus encrypted, rotated offline/offsite media | Offline recovery copy; independent failure domain | Media handling, rotation discipline, custody, restore access and stale-copy exposure |
| C — Local + remote self-hosted | Local repository plus independently administered remote host/repository | Control over location and access; can separate credentials and failure domains | Remote host hardening, network exposure, admin separation, monitoring and cost |
| D — Local + cloud object storage (not selected) | Local repository plus remote object storage with versioning/immutability where supported | Geographic separation and elastic capacity | Explicitly excluded by owner decision; no cloud destination |
| E — Offsite-only | Remote repository without local copy | Fewer local storage requirements | Network dependency and slower recovery; no local fallback |

A destination is not considered independent merely because it is a different directory or volume name. The owner selected a separate local disk plus offsite media; cloud destinations are excluded. Threat model, operator access, recovery bandwidth, media rotation and offline immutability still require operational evidence.

### Key custody options

Backup encryption keys are distinct from owner recovery keys and device private keys.

- **A — Owner-held recovery secret:** owner controls an offline recovery copy; operational automation receives only the minimum repository credential needed for scheduled backup.
- **B — Host-held secret with offline owner escrow:** service host stores a protected operational secret; owner retains a separately verified offline recovery copy under controlled access.
- **C — Split custody:** separate operators/locations hold independently required components; recovery requires the documented quorum. Strong separation, higher operational complexity and risk of lockout.
- **D — Dedicated secret-management service:** key material is retrieved through a narrowly scoped machine identity; requires separate service availability, access policy, audit and recovery plan.
- **E — Hardware-backed custody:** supported hardware security boundary protects key-encryption material; requires platform compatibility, backup/replacement and disaster-recovery evidence.

For every option specify who can create, use, rotate, escrow and recover keys; whether a compromised host can decrypt historical backups; how lost operators/keys are handled; and how recovery is tested without exposing secrets. Never put plaintext keys in backup archives, source control, logs, ordinary environment dumps or the same failure domain as the only repository copy. Owner-selected custody is an owner-held key plus offline escrow. The detailed operational procedure and recovery evidence remain to be documented; no secret-management vendor is selected.

### Retention options

ADR-0008 currently provides a baseline input of **14 automatic daily snapshots and 3–5 manual snapshots**. This ADR does not silently replace that baseline. Candidate policies for owner review:

| Option | Policy shape | Trade-off |
|---|---|---|
| A — Baseline-only | 14 daily plus 3–5 manual snapshots | Simple and consistent with ADR-0008; limited long-horizon recovery |
| B — Daily + weekly + monthly | 14 daily, selected weekly checkpoints and a bounded monthly history | Better recovery from delayed discovery; greater storage |
| C — Tiered by data class | Separate retention for database, blobs, configuration/manifests and audit evidence | Matches recovery value and legal retention; more policy complexity |
| D — Immutable window + rolling tiers | Short immutable/offline protection window plus rolling daily/weekly/monthly retention | Better ransomware resistance; storage and operational constraints |

A policy must define snapshot frequency, minimum successful copies, prune/forget ordering, legal-hold behavior, deletion propagation, storage governor, failed-backup alerting, maximum age of last verified restore and retention of sanitized drill evidence. The owner selected weekly/monthly tiering in addition to the ADR-0008 baseline; exact tier counts, pruning implementation and evidence remain to be documented.

### Restic release/version options

- **A — Pin an exact stable release and verified upstream checksum/signature** in a future versioned tool manifest; document platform artifacts and upgrade/rollback procedure.
- **B — Pin a reviewed source commit and build reproducibly** where release artifact provenance or platform packaging requires it.
- **C — Pin a distribution-packaged release** only if its version lag, patch provenance, reproducibility and support lifecycle are acceptable and recorded.

The project inventory currently records restic as the selected engine family, while exact release/commit, artifact provenance and license/notice evidence are not confirmed. Compare release cadence, security fixes, supported platforms, repository format compatibility, restore compatibility and reproducible provenance. A version pin must include checksum/signature verification, source URL, release date, license/notice evidence and tested upgrade/rollback path. The owner selected the rule to pin an exact stable release only after upstream signature and/or checksum verification. The specific version string/commit remains unpinned until provenance evidence is checked.

### Restore drill variants and required proof

1. **A — Isolated periodic restore:** restore a representative snapshot into a clean isolated environment; verify manifest, repository integrity, database integrity, owner isolation and operation/memory invariants.
2. **B — Failure-injection drill:** additionally inject wrong/missing key, missing pack/chunk, truncated transfer, interrupted restore, unavailable destination, corrupted database, schema mismatch and revoked-device-in-snapshot cases.
3. **C — Full recovery exercise:** simulate loss of the primary host and credentials; recover key material through the selected custody process, restore all required data classes, re-establish one authority and measure end-to-end RPO/RTO.

A drill record includes snapshot/repository ID, restic release/build identity, manifest/schema versions, data volume, checksum/integrity results, key identifiers (never values), restore environment, elapsed time by phase, peak disk usage, measured RPO/RTO, injected failures, owner/device/permission state, operation IDs/ACKs/tombstones, memory provenance/deletion, audit continuity and explicit promotion decision. Restore into isolation first; never overwrite the source as the initial test.

### Non-decisions

The owner selected separate local disk plus offsite media, owner-held key plus offline escrow, 14 daily and 3–5 manual snapshots with weekly/monthly tiering, exact stable restic release with signature/checksum verification, and isolated restore with failure injection. Cloud destinations are explicitly excluded. No named provider or secret-management vendor is selected. The exact restic version/commit, operational schedule and implementation evidence remain open. restic remains the fixed engine. Status remains **Proposed**. No secrets, manifests, dependencies, backup jobs or production-readiness claims are introduced by this ADR.


## Owner decision — restic operating model (2026-12-15)

**Selected by the project owner; do not reopen or substitute these choices.**

- Destination: separate local disk plus offsite media; cloud destination excluded.
- Key custody: owner-held key plus offline escrow; backup repository must not contain the owner's offline escrow key.
- Retention: ADR-0008 baseline of 14 daily and 3–5 manual snapshots, extended with weekly/monthly tiering.
- Version: exact stable restic release, verified by upstream signature and/or checksum before pinning.
- Restore drill: isolated restore plus failure injection.
- Overall: restic + separate local disk/offsite media + owner-held key/offline escrow + 14 daily/3–5 manual/weekly/monthly retention + exact verified stable release + isolated restore/failure-injection drill.

No cloud provider or secret-management vendor is selected. Cloud backup destinations are excluded by the owner decision. restic remains the selected engine; no alternative backup engine may be substituted. The exact restic release remains to be identified and pinned with provenance evidence. These decisions do not authorize production backup rollout or a production-readiness claim. The ADR lifecycle status remains **Proposed**; no Accepted status is assigned.
