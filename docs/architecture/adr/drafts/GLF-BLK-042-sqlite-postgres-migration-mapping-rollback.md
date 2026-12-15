# ADR draft — GLF-BLK-042 SQLite to PostgreSQL data and identity migration

- Status: Proposed — idempotent runner selected in ADR-050; mapping and rollback evidence gates remain
- Date: 2026-12-15
- Related: ADR-0010, ADR-0012, ADR-0015, ADR-0028; GLF-BLK-006, 035, 041

> Requirements draft. The owner selected a project-owned, tool-neutral idempotent runner in ADR-050; mapping, consistency and rollback requirements remain.

## Context and requirements

Migration must preserve owner data, operation history, permissions, tombstones, memory provenance, deletion semantics and recoverability while moving from SQLite-backed profiles to authoritative PostgreSQL. Tool-first ETL risks encoding incorrect semantics.

## Decision

The owner selected a **project-owned, tool-neutral idempotent migration runner** in ADR-050. This is a controlled data-migration/import contract into Mother Core/PostgreSQL, not an authority handoff from Core Lite. Mother Core remains the sole shared authority throughout; this draft does not authorize migration or cutover.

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

Критерии и тесты, перечисленные выше, остаются обязательными evidence gates после owner decision и до любой миграции.

## Migration and exit strategy

Сохранять versioned contracts и обратимый путь; замена компонента не должна менять authority, данные или гарантии безопасности. Rollback должен учитывать уже принятые операции и не терять подтверждённые записи.

## Approval

- Owner decision: Recorded 2026-12-15 in the Owner decision section; technical evidence and lifecycle status remain open.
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


## Mapping, reconciliation and rollback options — owner decision recorded below

The migration executor is fixed: the project-owned idempotent runner selected in ADR-050. The alternatives below concern data semantics and migration control only; they do not reopen tool selection or authorize execution/cutover.

### Entity and identifier mapping

| Data class | Invariant | Candidate mapping approaches (not selected) |
|---|---|---|
| Owner/profile | Immutable owner ID and strict owner partition; no inferred cross-owner merge | Preserve UUID/text ID byte-for-byte; or deterministic namespace-qualified mapping with a permanent source→target crosswalk |
| Device/public-key identity | Stable device ID and public-key fingerprint; revoked identity remains revoked | Preserve source IDs and key fingerprints; or crosswalk only if target type/namespace collision is demonstrated |
| Permissions | Preserve grant identity, subject/resource/action/scope, version and revocation | Direct row mapping with explicit enum/version translation; or normalized target grant tables with lossless crosswalk |
| Conversations/messages | Preserve owner, conversation/message identity, causal ordering and ciphertext references | Preserve IDs and timestamps with explicit UTC normalization; or stable composite key only when source identifiers are not globally unique |
| Memory/history | Preserve record IDs, version chain, provenance, supersession and deletion markers | Append-only version-row mapping; or parent record plus immutable history table with source version crosswalk |
| Operations/outbox | Preserve operation ID, idempotency key, causal refs, state and durable ACK | Exact identifier/state preservation; or explicit crosswalk with one-to-one proof (never mint IDs silently) |
| Tombstones/deletions | Preserve tombstone identity, scope, causal/version data and purge semantics | First-class tombstone rows; or target deletion ledger with exact source crosswalk |
| Attachments/blobs | Preserve content identity, ciphertext, metadata and owner linkage | Content-addressed immutable object mapping; or opaque blob ID crosswalk with ciphertext hash validation |
| Audit/configuration | Preserve event identity, sequence/provenance and schema semantics | Append-only event mapping; versioned configuration transform with reversible manifest |

For every entity and semantically meaningful field, the versioned mapping manifest must define source/target schema revision, source and target key, owner partition, parent relation, null/default behavior, enum transform, timestamp precision/timezone, encryption boundary, PII class, conflict rule, deletion semantics, checksum inputs, reconciliation query and rollback representation. Unknown fields and enum values are quarantined, not discarded or guessed.

### Schema versioning options

- **A — Explicit schema ledger:** source and target each expose a monotonically versioned schema identifier; runner accepts only declared source→target mapping versions.
- **B — Versioned migration manifest:** each run pins schema fingerprints plus a separately versioned mapping manifest; a reviewed compatibility table permits known source versions.
- **C — Hybrid:** schema ledger is authoritative while the immutable run manifest captures exact fingerprints, mapping version, runner build and snapshot identity.

All approaches must reject unknown schema drift before writes, support deterministic dry-run output, and make the mapping artifact reproducible. Selection remains open.

### Reconciliation options

- **A — Freeze-and-compare:** pause source writes, take a consistent snapshot, import, then compare per-owner/per-entity counts, key sets, referential integrity, semantic fields and deterministic checksums. Simpler proof boundary; requires a controlled write freeze.
- **B — Snapshot plus append-only change journal:** copy a consistent snapshot, capture subsequent source mutations in a durable ordered journal, replay to a verified high-water mark, then fence source writes and reconcile. Less freeze time; more ordering, replay and failure complexity.
- **C — Dual-read shadow verification (not dual-write):** import to target, compare deterministic read projections while source remains sole writer, then freeze and final-reconcile before single-writer cutover. Useful for detecting mapping defects; requires carefully defined read equivalence.

No last-write-wins policy is assumed. Conflicts require a deterministic domain rule or quarantine plus owner-visible resolution. Acknowledged operations, idempotency outcomes, tombstones and revocations must reconcile exactly. Pending operations must be reauthorized against current device/permission state after migration; enqueue-time authorization is insufficient.

### Encrypted transfer options

- **A — Encrypted transport channel:** transfer over authenticated TLS with strict peer/authority verification; source and target storage encryption remain independent.
- **B — Encrypted export bundle:** serialize an allowlisted snapshot into an authenticated encrypted archive, with separately delivered key material and a signed manifest.
- **C — Hybrid:** TLS transfer of an encrypted, checksummed bundle; verify manifest and ciphertext hashes before import.

Never export private device keys, bearer/session tokens, password plaintext, recovery secrets or active challenges. Opaque encrypted payloads are checked through authenticated metadata and ciphertext hashes; decryption is not required for migration integrity. TLS transport plus an encrypted bundle are selected. The exact encrypted-bundle format and its key-handling procedure remain evidence/implementation details; no external migration framework or new dependency is selected.

### Rollback options

| Option | Before cutover | After cutover | Principal trade-off |
|---|---|---|---|
| A — Snapshot restore (owner-selected rollback element) | Restore/retain the source snapshot; target staging is discarded | Restore old authority only if no target writes were accepted, otherwise freeze and reconcile first | Simple boundary, narrow safe rollback window |
| B — Forward-fix (owner-selected rollback element) | Correct target mapping and resume idempotent runner | Keep target authoritative and repair data through a versioned corrective migration | Avoids reverse mapping; requires confidence in target repair |
| C — Reverse mapping / journal replay | Not normally needed | Reverse-map only when proven lossless, or replay a durable post-cutover operation journal into the restored source | Strongest continuity potential; highest proof burden |
| D — Stop-and-recover | Preserve both snapshots and evidence; no authority switch | Freeze shared writes, preserve accepted-operation journal, require owner-directed recovery | Safest when semantics cannot be proven; availability cost |

Rollback is never merely a connection-string flip. At every point there is exactly one writable authority. If reverse mapping is not proven lossless, writes stop; accepted operations are not silently dropped, duplicated or reissued with new IDs. Revocations and tombstones must never be undone by rollback.

### Migration fixtures and evidence corpus

Build synthetic, deterministic fixtures covering: multiple owners with overlapping local identifiers; null/legacy fields; every enum value plus unknown values; timestamp offsets and precision boundaries; duplicate and colliding IDs; parent/child ordering; memory version branches/provenance/deletion; pending/accepted/rejected operations; duplicate idempotency keys; ACK variants; tombstones and purge markers; revoked devices/grants; encrypted payloads and missing blobs; interrupted batches and corrupted manifests.

Each fixture has expected canonical target rows, checksums, quarantine outcomes and rollback expectations. Include property-based and metamorphic tests where practical: repeated execution produces identical output; replaying a completed batch changes nothing; source ordering does not change deterministic mapping; unknown values never disappear; owner partitions never cross.

### Non-decisions and cutover gate

The owner selected the complete mapping, hybrid schema ledger plus versioned manifest, snapshot plus ordered change journal, TLS plus encrypted bundle, and snapshot restore plus forward-fix. The project-owned idempotent runner remains the executor. This migration does not make Core Lite an authority or fallback. Dual-write is prohibited; operation IDs, idempotency keys, ACKs and tombstones must be preserved. No migration or cutover is authorized. The ADR lifecycle status remains **Proposed** while mapping fixtures, reconciliation and rollback evidence are outstanding.


## Owner decision — migration semantics (2026-12-15)

**Selected by the project owner; do not reopen or substitute these choices.**

- Mapping: complete explicit mapping for owner, device, permissions, conversations, memory, operations, ACK and tombstones.
- Schema versioning: hybrid schema ledger plus versioned migration manifest.
- Reconciliation: consistent snapshot plus durable ordered change journal. Freeze-and-compare and shadow-read are rejected.
- Encrypted transfer: hybrid authenticated TLS transport plus encrypted bundle.
- Rollback: hybrid snapshot restore plus forward-fix.
- Fixtures: deterministic fixtures must cover ID collisions, repeated execution/replay, lost ACK, tombstones, memory history, encrypted data and interrupted migrations.
- Overall: project-owned idempotent runner + snapshot/change journal + TLS/encrypted bundle + snapshot restore/forward-fix.
- Dual-write is not permitted.
- Operation IDs, idempotency keys, ACK identities/outcomes and tombstones must be preserved exactly; they are not replaced or silently regenerated.

These choices define the target migration design, not permission to execute a migration or cut over authority. No implementation/dependency change or production-readiness claim is made. The ADR lifecycle status remains **Proposed**; no Accepted status is assigned.
