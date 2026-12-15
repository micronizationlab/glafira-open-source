# ADR draft — GLF-BLK-042 SQLite to PostgreSQL data and identity migration

- Status: Proposed — owner decision pending
- Date: 2026-12-15
- Related: ADR-0010, ADR-0012, ADR-0015, ADR-0028; GLF-BLK-006, 035, 041

> Unnumbered draft. Mapping, consistency and rollback come before migration tool selection.

## Context and requirements

Migration must preserve owner data, operation history, permissions, tombstones, memory provenance, deletion semantics and recoverability while moving from SQLite-backed profiles to authoritative PostgreSQL. Tool-first ETL risks encoding incorrect semantics.

## Decision

No migration tool selected. First approve a canonical source-to-target mapping and rollback contract.

### Mapping artifact (required per table/entity)

Record source schema/version; target schema; owner partition key; primary/foreign key mapping; null/default transformation; timestamp/timezone rules; enum/status mapping; encryption/key boundary; deletion/tombstone semantics; conflict policy; checksum method; PII class; rollback representation. Explicitly exclude session tokens, private keys, ephemeral cache and transient locks from migration.

### Migration sequence

1. Snapshot source and prove backup restore.
2. Run read-only inventory and deterministic dry-run; report discrepancies.
3. Establish write freeze or versioned change capture; define reconciliation of concurrent outbox operations.
4. Copy in dependency order using stable IDs and idempotent checkpoints.
5. Validate counts, FKs, owner isolation, operation IDs/ACKs/tombstones, content checksums and deletion state.
6. Owner-approved cutover; issue fresh sessions; route authoritative writes only to PostgreSQL.
7. Retain immutable pre-cutover snapshot and bounded rollback window.

### Rollback contract

Rollback is not a connection-string switch. Before cutover, restore source snapshot. After cutover, reverse-map accepted writes only if lossless semantics are proven, or freeze writes and reconcile a durable post-cutover operation journal. If reverse mapping cannot be proven, stop writes and require owner-directed recovery; never silently downgrade authority or discard accepted operations.

## Alternatives considered

| Alternative | Advantages | Risks |
|---|---|---|
| Mapping-first staged idempotent migration | Auditable and tool-neutral | Requires complete schema and conflict inventory |
| One-shot ETL | Fast initial run | Weak resume and rollback guarantees |
| Logical replication / CDC | May reduce freeze duration | Compatibility and operations complexity |
| Defer migration | Avoids immediate risk | Blocks central authority transition |

## Required evidence before tool comparison

Complete mapping matrix; representative dataset; write-freeze/change-capture choice; conflict rules; interrupted-run resume; pre/post-cutover rollback drill; measured downtime, disk headroom, WAL growth, RPO/RTO. Candidate native dump/restore, logical replication, application migration runner and frameworks remain unselected.

## Рекомендация (не решение)

Предлагается начать с **versioned mapping + tool-neutral idempotent migration runner**, а не с одноразового ETL. Для первичной выгрузки можно проверить штатные PostgreSQL dump/restore, но они сами по себе не решают identity mapping, tombstones, concurrent outbox и post-cutover rollback. Logical replication/CDC рассматривать только если измеренный downtime этого потребует. Ни один инструмент пока не выбран.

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
