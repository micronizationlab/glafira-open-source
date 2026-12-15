# ADR draft — GLF-BLK-050 SQLite to PostgreSQL migration tool selection

- Status: Proposed — owner selection recorded; evidence and implementation gates remain
- Date: 2026-12-15
- Related: GLF-BLK-042 SQLite/PostgreSQL migration mapping and rollback; GLF-BLK-041 identity authority; ADR-0010, ADR-0012, ADR-0015, ADR-0028

> Separate tool-selection study. GLF-BLK-042 remains the source of migration semantics; this draft compares implementation approaches without selecting one.

## Context and decision boundary

GLF-BLK-042 requires a versioned mapping, deterministic dry-run, stable IDs, owner isolation, idempotent checkpoints, exact preservation of operation IDs/ACKs/tombstones, deletion semantics, checksums and a proven rollback boundary. Tool choice must not redefine these semantics.

No migration tool is selected. The goal is to compare candidate approaches against the same representative dataset and failure matrix. This ADR does not authorize migration, schema changes, new dependencies or production cutover.

## Decision

**Owner-selected approach (2026-12-15): project-owned, tool-neutral idempotent migration runner.**

- **Selected:** A GLAFIRA-owned runner implementing versioned mappings, deterministic dry-runs, idempotent batches/checkpoints, reconciliation and reports.
- **Rejected:** Native database utilities as the migration executor, logical replication / CDC, and general ETL frameworks.
- **Execution boundary:** The runner must preserve the migration semantics defined by GLF-BLK-042. The selected approach does not authorize schema changes, a migration run, cutover or a new dependency.

The alternatives below remain in the historical comparison for traceability only. They are not open candidates for re-selection unless the owner explicitly reopens this decision.

1. **Project-owned, tool-neutral migration runner (selected)** — versioned mapping manifest plus deterministic, idempotent batch execution, checkpoints, reconciliation and report generation.
2. **Native database utilities (rejected)** — not selected as the migration executor.
3. **Logical replication / change-data-capture (CDC) (rejected)** — not selected.
4. **General ETL/migration framework (rejected)** — not selected.


## Comparison

| Criterion | Project-owned runner | Native DB utilities | Logical replication / CDC | General ETL framework |
|---|---|---|---|---|
| Canonical field mapping | Explicit versioned contract | Must be implemented around utility | Must be implemented around stream | Depends on framework; prove fidelity |
| Idempotent resume | First-class design target | Wrapper/checkpoint logic required | Position/checkpoint semantics require proof | Framework-specific; test replay |
| Stable IDs, tombstones, ACKs | Directly expressible | Requires mapping/reconciliation layer | Requires semantic translation | Must be proven, not assumed |
| Downtime | Depends on freeze/batch strategy | Snapshot + freeze may be simpler | Potentially lower, with added complexity | Depends on connector/runtime |
| Rollback after cutover | Explicit operation journal and reverse-map gate | Not solved by dump/restore alone | Requires reverse capture or write freeze | Framework-specific; not automatic |
| Dependency / operations cost | Project maintenance burden | Uses database tooling already present, but orchestration remains | Additional operational components likely | Potential framework/runtime burden |

No performance, compatibility or licensing claims are made without a pinned candidate release and reproducible test.

## Hard acceptance gates

- 100% inventory and mapping coverage for persisted tables and semantically significant fields; unknown fields quarantined.
- Stable owner, device, operation and idempotency identifiers; no cross-owner merge.
- Exact reconciliation of operation IDs, durable ACK outcomes, tombstones, memory provenance and deletion state.
- Deterministic checksums and repeatable dry-run output from the same snapshot.
- Interrupted-run resume and replay of completed batches without duplicates or skipped records.
- Single-writer cutover; no dual-write authority interval.
- Rollback drill preserving post-cutover accepted operations, or a safe write-stop requiring owner-directed recovery.
- Measured duration, disk/WAL headroom, freeze interval and resource use on representative data.
- Artifact-specific license, provenance, version and dependency review before any tool is adopted.

## Evidence plan

Run the same source snapshot and mapping matrix through each viable candidate. Record source/target schema revisions, snapshot ID, mapping version, per-owner/per-entity counts, checksums, quarantined records, conflicts, operation reconciliation, elapsed time, disk/WAL headroom, restart behavior and rollback outcome. Inject duplicate batches, interrupted writes, unsupported enums, owner-key collisions, missing tombstones and post-cutover writes.

Do not evaluate a candidate by throughput alone. A fast copy that cannot prove semantic reconciliation or rollback fails the gate.

## Owner selection and implementation conditions

The owner selected the project-owned, tool-neutral idempotent runner on 2026-12-15. Native database utilities, CDC and general ETL frameworks are rejected and must not be substituted or re-proposed unless the owner explicitly reopens the decision.

The runner must implement GLF-BLK-042's versioned mapping, deterministic dry-run, stable identifiers, idempotent checkpoints, exact ACK/tombstone/deletion reconciliation, checksums, interruption recovery and rollback boundaries. The selection does not authorize schema changes, production migration, cutover or dependency additions. The hard acceptance gates and evidence plan in this ADR remain mandatory.

## Consequences

**Positive:** separates migration semantics from execution technology and makes tool replacement possible.

**Trade-offs:** the project must maintain mapping and reconciliation logic; CDC or framework adoption could add operational and licensing complexity.

## Approval

- Owner decision: Recorded — 2026-12-15.
- Selected approach: Project-owned, tool-neutral idempotent migration runner.
- Rejected approaches: Native database utilities as executor; CDC/logical replication; general ETL framework.
- Dependency authorization: No new dependency authorized.
- Migration/cutover authorization: Not granted by this selection; all semantic, rollback and operational gates remain mandatory.
- Decision date: 2026-12-15.

## Governance boundary

The owner selection is fixed: a project-owned, tool-neutral idempotent migration runner. Native database utilities as executor, CDC/logical replication and general ETL frameworks are rejected; do not reselect them unless the owner explicitly reopens the decision. GLF-BLK-042's broader registration state is not changed by this ADR update. No schema, migration runtime, workflow or dependency change is authorized here. No code, RRS, WS13–WS16 or Voice changes. No production-readiness claim.
