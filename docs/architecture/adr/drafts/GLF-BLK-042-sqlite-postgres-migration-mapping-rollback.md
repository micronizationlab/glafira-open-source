# ADR draft — GLF-BLK-042 SQLite to PostgreSQL data and identity migration

- Status: Proposed — idempotent runner selected in ADR-050; mapping and rollback evidence gates remain
- Date: 2026-12-15
- Related: ADR-0010, ADR-0012, ADR-0015, ADR-0028; GLF-BLK-006, 035, 041

> Requirements draft. The owner selected a project-owned, tool-neutral idempotent runner in ADR-050; mapping, consistency and rollback requirements remain.

## Context and requirements

Migration must preserve owner data, operation history, permissions, tombstones, memory provenance, deletion semantics and recoverability while moving from SQLite-backed profiles to authoritative PostgreSQL. Tool-first ETL risks encoding incorrect semantics.

## Decision

The owner selected a **project-owned, tool-neutral idempotent migration runner** in ADR-050. This draft retains the canonical source-to-target mapping, consistency and rollback contract; selection does not authorize migration or cutover.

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

Complete mapping matrix; representative dataset; write-freeze/change-capture choice; conflict rules; interrupted-run resume; pre/post-cutover rollback drill; measured downtime, disk headroom, WAL growth, RPO/RTO. The project-owned idempotent runner is selected; native DB utilities as executor, CDC and general ETL frameworks are rejected by ADR-050.

## Рекомендация (не решение)

Зафиксированный выбор владельца — **собственный tool-neutral idempotent migration runner** (ADR-050). Native DB utilities как исполнитель, CDC и general ETL framework отклонены. Mapping matrix, идемпотентность, reconciliation, checksums, interruption recovery и rollback остаются обязательными доказательными gates. Выбор не разрешает запуск миграции, cutover или добавление зависимостей.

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


## Canonical mapping and invariants

The mapping matrix is a release artifact, not an informal spreadsheet. It must be versioned with the source and target schema revisions and include one row per persisted entity/table and one row per semantically significant field. The inventory must cover, where present: owner and profile records; device identities and public keys; permission grants; conversations and message metadata; encrypted payload references; memory records, provenance and version history; operation log, idempotency keys, ACKs and tombstones; attachments and content-addressed blobs; settings; audit events; retention/deletion markers.

For each mapping row record: stable source key; target key; owner partition; parent/child relation; required/nullable status; default transformation; enum conversion; timestamp normalization (UTC plus original offset only when semantically needed); precision loss; encryption-at-rest boundary; PII classification; conflict rule; deletion behavior; deterministic checksum input; reconciliation query; rollback representation. Unknown columns and unsupported enum values are quarantined, never silently dropped or coerced.

## Owner isolation and identity mapping

- Preserve immutable owner IDs and explicit owner partitioning; no cross-owner merge or inferred identity match.
- Device IDs and public-key fingerprints remain stable references, but private keys and device-held secrets are never exported.
- Reconcile device revocation state and permission grant versions before any target authority becomes writable.
- Session tokens, password material, recovery keys, active challenges, ephemeral cache, transient locks and process-local state are excluded.
- Any collision in owner, device, operation or idempotency identifiers is a hard stop requiring an explicit resolution record.

## Outbox, deletion and conflict semantics

- Preserve operation IDs, idempotency keys, causal references, durable ACK outcomes and tombstones exactly; never mint replacement IDs merely because storage changes.
- Reconcile queued operations against the authoritative post-migration permission/device state. Enqueue-time authorization is not sufficient.
- Preserve soft-delete, confirmed purge, retention expiry and legal-hold distinctions where the source model defines them. A deleted record must not reappear because a target row is absent.
- Define deterministic handling for source writes observed during inventory/copy: freeze writes, or use a versioned change journal with a proven high-water mark. “Last write wins” is prohibited unless the domain explicitly defines it and the evidence proves no lost accepted operation.
- Duplicate/replayed batches must be idempotent. Partial batch failure records a durable checkpoint and can resume without duplicate rows or skipped tombstones.

## Validation gates

1. Schema inventory and mapping coverage are 100% for persisted tables/fields; all exceptions are listed with owner-visible impact.
2. Source and target counts reconcile by owner and entity type; every mismatch is explained.
3. Primary/foreign keys, uniqueness, owner isolation and referential integrity pass.
4. Operation IDs, ACKs, idempotency outcomes and tombstones reconcile exactly.
5. Memory version/provenance and deletion semantics reconcile exactly.
6. Content checksums are deterministic and compared for all migratable payloads; encrypted opaque payloads are validated by authenticated metadata and ciphertext hashes without decrypting or exporting keys.
7. A dry-run is repeatable from the same snapshot and produces the same manifest/checksum summary.
8. An interrupted migration resumes from verified checkpoints; replaying a completed batch changes no result.
9. Rollback drill demonstrates preservation of post-cutover accepted operations or explicitly stops writes pending owner-directed recovery.
10. Cutover and rollback each prove a single writable authority; no dual-write interval is allowed.

## Evidence and owner gate

The migration report must include source/target schema revisions, snapshot identifier, mapping version, per-owner/per-entity counts, checksum totals, quarantined records, conflicts, operation reconciliation, elapsed time, disk/WAL headroom, freeze duration, RPO/RTO observations and rollback outcome. Any unresolved data loss, owner-isolation discrepancy, missing tombstone or unproven reverse mapping blocks cutover. The owner-selected runner is recorded in ADR-050; this requirements draft remains Proposed while mapping and rollback evidence gates remain. No migration execution, cutover or dependency addition is authorized.
