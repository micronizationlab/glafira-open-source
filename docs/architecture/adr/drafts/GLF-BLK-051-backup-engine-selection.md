# ADR draft — GLF-BLK-051 Backup engine selection for GLF-BLK-047

- Status: Proposed — owner selection recorded; evidence and implementation gates remain
- Date: 2026-12-15
- Related: GLF-BLK-047 backup/restore drill; ADR-0008, ADR-0010, ADR-0015; GLF-BLK-035

> Separate candidate comparison. GLF-BLK-047 remains the authoritative restore contract and drill gate; this draft does not select an engine or destination.

## Context and decision boundary

The project requires recoverable, encrypted backups across SQLite and PostgreSQL data, filesystem/blob payloads, manifests and configuration. Database consistency, key separation, retention, integrity validation and isolated restore must be proven. A backup product's feature list or successful file upload is not evidence of recoverability.

GLF-BLK-047 requires a tool-neutral restore drill before selection. This draft defines the candidate set and comparison criteria; it does not bypass that drill or authorize a production schedule.

## Decision

**Owner-selected backup engine (2026-12-15): restic.**

- **Selected:** restic as the file/repository backup engine.
- **Rejected:** Kopia, Borg, and the proposed combined native-PostgreSQL-plus-file-backup engine/workflow.
- **Boundary:** Selecting restic does not remove the requirement for a database-consistent SQLite/PostgreSQL snapshot/export and coordinated restore. It does not select a destination, encryption library/key service, retention policy or production schedule.

The alternatives below remain in the historical comparison for traceability only. They are not open candidates for re-selection unless the owner explicitly reopens this decision.

1. **restic (selected)** — encrypted, deduplicated file/repository backup engine; database-consistent snapshots still require explicit coordination and validation.
2. **Kopia (rejected).**
3. **Borg (rejected).**
4. **Native PostgreSQL backup facilities as the selected backup solution (rejected).**
5. **Combined database-native + file-backup workflow as the selected engine/workflow (rejected).**

restic is not itself evidence of database consistency or complete disaster recovery. The mandatory restore-drill and data-integrity gates below remain controlling.


## Comparison framework

| Criterion | restic | Kopia | Borg | Native PostgreSQL | Combined workflow |
|---|---|---|---|---|---|
| File/blob coverage | Candidate | Candidate | Candidate | Not general file backup | Candidate |
| PostgreSQL consistency / WAL | Requires coordinated DB snapshot/export | Requires coordinated DB snapshot/export | Requires coordinated DB snapshot/export | Native DB role | Explicitly combines roles |
| SQLite consistency | Requires safe snapshot coordination | Requires safe snapshot coordination | Requires safe snapshot coordination | Not applicable | Must include SQLite snapshot step |
| Encryption / key separation | Verify drill and key lifecycle | Verify drill and key lifecycle | Verify drill and key lifecycle | Verify DB backup encryption boundary | One manifest, separate key custody |
| Retention / pruning | Test exact policy and restore points | Test exact policy and restore points | Test exact policy and restore points | DB/WAL retention policy required | Cross-component retention orchestration |
| Portability / recovery | Isolated restore proof required | Isolated restore proof required | Isolated restore proof required | DB-version/restore procedure proof | End-to-end bundle and ordering proof |
| Operational burden | Repository and DB coordination | Repository and DB coordination | Repository and DB coordination | DB operations and separate file coverage | Highest orchestration complexity |

All cells describe evaluation questions, not verified product ratings. Versions, editions, licenses, platform support and transitive notices remain unverified.

## Mandatory comparison workload

Apply the same representative data volume and failure matrix to every viable candidate:

- Consistent SQLite and PostgreSQL snapshots under concurrent writes.
- Filesystem/blob and manifest inclusion, with explicit exclusions for private device keys, session tokens, passwords, active challenges and plaintext recovery secrets.
- Wrong/missing key, truncated archive, missing chunk, interrupted backup, interrupted restore and corrupted database page.
- Secondary destination unavailable, destination tampering, schema mismatch and full host loss.
- Restore to an isolated clean environment; validate owner isolation, device revocation, permissions, operation IDs/ACKs/tombstones, memory provenance/deletion and referential integrity.
- Measure RPO/RTO, throughput, peak disk use, restore time, storage overhead, backup window and operator actions.
- Demonstrate key recovery separately from backup archive recovery. No plaintext fallback.

## Selection gates

A candidate fails if it cannot preserve database consistency, detect tampering, restore without modifying the source first, keep key material separate, preserve revocation/deletion state or provide a documented recovery path. A combined workflow must demonstrate atomic manifest completeness across database, file/blob and configuration components. Destination availability is not equivalent to backup success.

Before owner selection, publish a sanitized drill report, exact artifact/version/license evidence, retention/pruning behavior, key custody model, platform compatibility and measured cost/resource profile.

## Owner selection and implementation conditions

The owner selected restic on 2026-12-15. Kopia, Borg and the combined native-PostgreSQL-plus-file-backup workflow are rejected and must not be re-proposed unless the owner explicitly reopens the decision.

Use restic as the selected file/repository backup engine. Preserve the required database-consistency boundary: SQLite and PostgreSQL data must be captured through a safe, verifiable snapshot/export procedure before being included in a restic backup. The selection does not decide the destination, key custody/encryption-library design, retention/pruning settings or production schedule.

The isolated restore drill, integrity/tamper checks, owner/device/revocation/deletion reconciliation, key-recovery proof and measured RPO/RTO requirements remain mandatory before implementation is considered verified or production use is authorized.

## Consequences

**Positive:** separates database consistency from portable file backup and makes recovery evidence the deciding factor.

**Trade-offs:** a combined design requires orchestration, coordinated retention and end-to-end restore testing; a file engine alone cannot satisfy database recovery requirements.

## Approval

- Owner decision: Recorded — 2026-12-15.
- Selected engine: restic.
- Rejected options: Kopia; Borg; native PostgreSQL + file-backup combined workflow.
- Destination: Not selected.
- Encryption library/key service and key custody: Not selected.
- Implementation/production schedule: Not authorized by this selection; mandatory restore and security evidence remains a gate.
- Decision date: 2026-12-15.

## Governance boundary

The owner selection is fixed: restic. Kopia, Borg and the combined native-PostgreSQL-plus-file-backup workflow are rejected; do not reselect them unless the owner explicitly reopens the decision. Database-consistent SQLite/PostgreSQL snapshot/export remains a required input to the restic backup, not a competing engine selection. Destination, encryption library/key service, key custody, retention policy and production schedule remain undecided. GLF-BLK-047's broader registration state is not changed by this ADR update. No dependency, code, workflow, RRS, WS13–WS16 or Voice changes. No production-readiness claim.


## Owner selection confirmation — 2026-12-15

The owner-selected backup engine is **restic**. Kopia and Borg are not selected as backup engines. This decision is fixed and supersedes any earlier draft language that treated engine selection as pending. Destination and key custody decisions already recorded by the owner remain unchanged. Restore, integrity, key-recovery and database-consistency evidence gates remain mandatory. No dependency or implementation is authorized.
