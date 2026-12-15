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

Все перечисленные компоненты — кандидаты, не утверждённые зависимости. Точные версии, ревизии, editions, прямые/транзитивные лицензии, notices и platform compatibility — **не подтверждено**. Root LICENSE отсутствует и остаётся открытым риском; Apache-2.0 — направление проекта, не опубликованная лицензия.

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
