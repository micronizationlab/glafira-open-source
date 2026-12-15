# ADR draft — GLF-BLK-047 Backup and restore engine selection

- Status: Proposed — restore-drill-first; owner decision pending
- Date: 2026-12-15
- Related: ADR-0008, ADR-0010, ADR-0015; GLF-BLK-035

> Unnumbered draft. Prove restore requirements and run a representative drill before selecting a backup engine.

## Context and requirements

Project needs portable encrypted backups, retention, integrity validation, consistent PostgreSQL snapshots and restore across local and central data. ADR-0008 specifies local-first destinations, 14 automatic daily snapshots, 3–5 manual snapshots, storage governor and periodic test restores. File existence is not proof of recoverability.

## Decision

No backup engine selected. First define restore outcomes and execute a tool-neutral restore drill.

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

Only after the drill compare restic, Kopia, Borg, native PostgreSQL backup/snapshot tools and MinIO/object storage where relevant. A file-backup engine does not replace DB-consistent snapshots; object storage is not itself a backup policy.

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

Предлагается сначала выполнить **tool-neutral restore drill**, затем сравнить native PostgreSQL backup для согласованных DB snapshots с restic как возможным файловым/внешним backup adapter. Это разделяет DB consistency и portable file backup. Kopia/Borg сравнивать только по выявленным требованиям; MinIO рассматривать как destination, не как backup engine. Текущие версии/лицензии не подтверждены.

Окончательный выбор технологии и решение по переходу к следующей стадии остаются за владельцем. Версии и лицензии — **не подтверждено**.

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

Критерии и тесты, перечисленные выше, должны быть воспроизводимы, документированы и проверены на целевой платформе до owner decision.

## Migration and exit strategy

Сохранять versioned contracts и обратимый путь; замена компонента не должна менять authority, данные или гарантии безопасности. Rollback должен учитывать уже принятые операции и не терять подтверждённые записи.

## Approval

- Owner decision: Pending.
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

No backup engine, storage destination, encryption library, retention implementation or production schedule is selected by this ADR. Compare candidates only after the same drill workload and failure matrix are applied. The existing ADR-0008 retention requirements remain inputs to the comparison, not proof of implementation. Status remains Proposed; no code, dependency or production-readiness authorization is implied.
