# ADR draft — GLF-BLK-051 Backup engine selection for GLF-BLK-047

- Status: Proposed — owner decision pending
- Date: 2026-12-15
- Related: GLF-BLK-047 backup/restore drill; ADR-0008, ADR-0010, ADR-0015; GLF-BLK-035

> Separate candidate comparison. GLF-BLK-047 remains the authoritative restore contract and drill gate; this draft does not select an engine or destination.

## Context and decision boundary

The project requires recoverable, encrypted backups across SQLite and PostgreSQL data, filesystem/blob payloads, manifests and configuration. Database consistency, key separation, retention, integrity validation and isolated restore must be proven. A backup product's feature list or successful file upload is not evidence of recoverability.

GLF-BLK-047 requires a tool-neutral restore drill before selection. This draft defines the candidate set and comparison criteria; it does not bypass that drill or authorize a production schedule.

## Decision

No backup engine selected. Compare these candidates as distinct roles:

1. **restic** — candidate for encrypted, deduplicated file/repository backups; database-consistent snapshots still need coordination and a separate database-aware process.
2. **Kopia** — candidate for encrypted snapshot/repository backup; verify exact release, repository compatibility, retention semantics and restore behavior.
3. **Borg** — candidate for encrypted/deduplicated repository backups; verify platform fit, repository portability and operational model.
4. **Native PostgreSQL backup facilities** — candidate for database-consistent PostgreSQL backup/WAL recovery; does not alone cover SQLite, arbitrary files, blobs or a complete owner recovery package.
5. **Combined database-native + file-backup workflow** — candidate architecture pairing database-consistent snapshots with a file/repository engine under one manifest and restore orchestrator. This is a workflow option, not a named product.

Object storage (including S3-compatible systems) is a destination class, not a backup engine. MinIO or another destination must not be treated as a complete backup policy.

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

## Recommendation (not a decision)

Evaluate native PostgreSQL backup for transaction-consistent database recovery alongside one file-backup candidate (restic, Kopia or Borg) using the same drill. Prefer a combined workflow only if the evidence proves complete cross-component recovery and acceptable operational burden. Do not select restic or any other engine by catalogue metadata alone; do not treat object storage as the engine.

## Consequences

**Positive:** separates database consistency from portable file backup and makes recovery evidence the deciding factor.

**Trade-offs:** a combined design requires orchestration, coordinated retention and end-to-end restore testing; a file engine alone cannot satisfy database recovery requirements.

## Approval

- Owner decision: Pending.
- Selected engine/workflow: None.
- Destination: Not selected.
- Encryption library/key service: Not selected.
- Implementation authorization: Not granted.
- Decision date: Not assigned.

## Governance boundary

No backup engine, destination, encryption library, retention implementation, dependency or production schedule is selected. No code, workflow, RRS, WS13–WS16 or Voice changes. GLF-BLK-047 remains Proposed. No production-readiness claim.
