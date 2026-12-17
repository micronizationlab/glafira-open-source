# GLF-BLK-047 — restic restore-drill evidence plan

- Status: planning only; no implementation or production-readiness claim.
- Governing task: Issue #894.
- Task contract: `.autonomy/tasks/active/glf-047-restic-restore-drill-plan-001.json`.
- Base: `main` at `ae6fc165d450596a78288dc0e31a19e3f71d9e3b`.
- Scope: one documentation/planning task.

## 1. Owner decisions — fixed, not reopened

| Area | Owner-selected decision | Still open |
|---|---|---|
| Engine | restic | Exact stable release and verified artifact identity |
| Destinations | Separate local disk plus offsite media | Physical media rotation, operator procedure, independent failure-domain evidence |
| Cloud | Excluded | No cloud provider or object-storage destination may be introduced |
| Key custody | Owner-held key plus offline escrow | Create/rotate/escrow/recovery procedure and tested key-loss drill |
| Retention | 14 daily + 3–5 manual snapshots, extended by weekly/monthly tiers | Exact weekly/monthly counts, pruning order and evidence-retention details |
| Release provenance | Exact stable release only after upstream signature and/or checksum verification | Version string, release artifact, digest/signature evidence, notices and tested upgrade/rollback |
| Restore | Isolated clean-environment restore plus failure injection | Representative dataset, drill execution, measured RPO/RTO and owner review |

These decisions are binding inputs. This plan does not compare or substitute backup engines, reopen cloud destinations, select a provider, choose a secret-management product, set a production schedule or invent weekly/monthly counts.

## 2. Existing repository implementation — reuse before integration

The current repository already contains a substantial local encrypted backup path:

| Existing component | Verified current role | Boundary / missing evidence |
|---|---|---|
| `backup.py` | Uses SQLite's online backup API to create a consistent snapshot; refuses source/destination aliasing and overwrite | Does not manage a restic repository or offsite media |
| `encrypted_backup.py` | Versioned AES-256-GCM archive; authenticated metadata; restore validates SQLite integrity/schema and refuses unsafe publication | Its archive encryption/key model must be reconciled with restic repository encryption; do not silently create an ambiguous double-key design |
| `backup_key_store.py` | Windows CurrentUser DPAPI-protected backup-key blob under `data_dir/security`, separate from backup files | Host/user-bound operational storage is not the owner's independent offline escrow |
| `backup_retention.py` | Defaults to 14 automatic and 5 manual snapshots; manual excess requires explicit owner confirmation; protects newest verified recovery point | Weekly/monthly tiers are not implemented in this planner |
| `backup_scheduler.py` | Scheduled local encrypted snapshots; primary plus additional filesystem destinations; configurable daily/manual retention | Additional paths do not prove offsite independence or offline-media rotation; the code's default schedule is not approval of a production schedule |
| `backup_update.py` | Stages restore in isolation and verifies database invariants before activation | Existing local pre-update verification is not a restic host-loss recovery drill |

Existing tests cover local SQLite snapshots, encrypted archive round-trip, wrong-key rejection, tamper/truncation failure, key rotation, retention planning and parts of isolated restore. They do not prove restic repository creation, integrity, media rotation, recovery from lost host/key, or a full operational restore.

The current dependency ledger and GLUE Pack do not contain a pinned restic binary/package artifact. No exact restic release, checksum/signature, provenance record or release-specific notice is present in those inventories. The engine family is owner-selected; the exact binary is not yet pinned.

## 3. Integration questions that must be answered before code

1. **Snapshot input:** restic must receive a database-consistent snapshot/export and its versioned manifest, never an ad hoc copy of a live SQLite database. Snapshot creation remains owned by the database-aware existing path.
2. **Encryption layers:** decide and document whether restic stores the existing AES-256-GCM archive as an opaque payload, or whether the existing archive layer is adapted. Prove a single recoverable key-custody flow; do not accidentally require two undocumented secrets or weaken either layer.
3. **Key separation:** distinguish (a) GLAFIRA owner recovery key, (b) backup/archive key, (c) restic repository credential and (d) host-local DPAPI-protected operational copy. They are not interchangeable. The owner's offline escrow must not be stored only on the host or inside the repository it unlocks.
4. **Repository layout:** define what belongs in the restic repository: verified database snapshots, encrypted archives where retained, manifests, schema/application compatibility metadata and only explicitly allowlisted required files. Exclude live credentials, session tokens, device private keys, owner recovery secrets and transient challenges.
5. **Destination independence:** prove that the local repository is on a separate disk from live data and that offsite media is physically separate, offline when required, rotated and periodically read/verified. A different directory or volume label alone is not independence.
6. **Retention:** preserve the selected daily/manual baseline and add weekly/monthly tiers only after their counts, prune order, storage governor, deletion/hold behavior and minimum verified recovery-point rule are documented. Manual snapshot deletion remains owner-confirmed.
7. **Release lifecycle:** verify exact upstream release signature and/or checksum, platform artifact, source/tag identity, license and notices, repository-format compatibility, security fixes, upgrade path and rollback. Only then may a separate task propose an exact pin.

## 4. Restore drill sequence

1. Select a representative, synthetic or owner-approved sanitized data set and record its data classes, size and schema/application versions.
2. Create the database-consistent snapshot through the existing database-aware path. Record snapshot ID, schema version, source authority identity/version and manifest digest.
3. Verify the source snapshot and its archive/encryption metadata before ingesting it into the restic repository.
4. Back up to the separate local disk and offsite media according to the eventual owner-approved operational procedure. Verify each destination independently; a failed secondary copy must be reported as degraded protection, not as full success.
5. Restore from the local repository into a clean isolated target. Repeat from offsite media to prove the second failure domain is usable.
6. Verify restic repository integrity and all manifest/checksum/signature metadata; validate archive authentication/decryption where applicable.
7. Validate database integrity, foreign keys, schema compatibility, owner isolation, device status/revocations, permission grants, operation IDs, idempotency outcomes, durable ACKs, tombstones, memory provenance/version/deletion and audit continuity.
8. Prove that restored sessions are invalidated/reissued as required and that no revoked device or stale credential becomes usable.
9. Keep the restored target isolated until an explicit promotion decision confirms exactly one active authority/writer. Never overwrite the source as the first restore test.
10. Record the result, failure injections, elapsed time by phase, disk headroom, bytes transferred, errors, data-loss window and operator actions in a sanitized evidence bundle.

## 5. Failure-injection matrix

| Injection | Required result |
|---|---|
| Wrong or missing repository/archive key | Restore stops before promotion; no plaintext fallback or key bypass |
| Corrupt pack/chunk, checksum mismatch or tampered manifest | Integrity failure; source remains untouched |
| Truncated transfer or incomplete offsite media | Copy is not marked verified; retry/resume only from a verified boundary |
| Interrupted backup or restore | Resume from a verified checkpoint or restart cleanly; no partial promotion |
| Local disk unavailable/full | Explicit failure and degraded-protection state; do not claim a complete backup |
| Offsite media unavailable or stale | Local copy may be reported separately; offsite protection remains degraded |
| Primary host lost | Restore from the independent offsite copy using the owner-held escrow process |
| Database corruption or schema mismatch | Quarantine isolated restore; require compatible recovery/migration before promotion |
| Revoked device present in the snapshot | Revocation remains effective after restore |
| Owner/operation/ACK/tombstone mismatch | Block promotion; preserve evidence and require reconciliation |
| Interrupted promotion or stale authority | Exactly one writer; fail closed against split-brain |
| Lost backup key / unavailable offline escrow | No operator bypass and no plaintext recovery |

## 6. Recovery objectives and evidence

- RPO target: **≤24 hours**.
- RTO target: **≤8 hours**.

These are targets, not demonstrated guarantees. Measure actual recovery point and recovery time separately for local-disk restore and offsite-media restore using representative data. Record backup age at failure, restore start/end, bytes, throughput, peak disk usage, verification duration and any unavailable dependencies. A successful upload, repository check or file extraction alone is not a successful recovery.

## 7. Follow-up work boundaries

The plan identifies these later work packages; it does not open stacked/dependent PRs or authorize implementation:

1. Release-provenance evidence for one exact stable restic release. No binary pin until signature/checksum, platform artifact, license/notices and compatibility evidence are verified.
2. A narrowly scoped integration design for the existing snapshot/archive path, repository credentials, separate local disk and offsite media. Resolve encryption layering and key custody before code.
3. Retention and storage-governor mapping for daily/manual/weekly/monthly tiers, preserving the existing verified-recovery-point and owner-confirmation safeguards.
4. Isolated local and offsite restore drills with the failure matrix above, followed by sanitized measured evidence.
5. A separate owner-reviewed operational adoption decision. No production backup rollout or production-readiness claim before successful drills and measured RPO/RTO.

Each follow-up must be a single independently reviewable task based directly on the then-current `main`; no stacked PRs. If one task requires another, wait until its prerequisite is merged before creating the next PR.

## 8. Explicit non-decisions and exclusions

- No exact restic version, artifact, binary path, package manager or command invocation is selected here.
- No cloud destination, cloud provider, secret manager or external backup service.
- No new backup encryption format or key custody implementation.
- No production backup schedule or exact weekly/monthly retention counts.
- No database selection, PostgreSQL decision, persistence/authority decision, schema migration or authority cutover.
- No changes to application code/tests, dependency manifests/lockfiles, runtime configuration, CI/workflows, secrets, branch protection, required checks, RRS, Voice, Android or Windows builds.
- Existing Windows/Core Lite backup code is documented as reuse evidence, not promoted into a production authority or declared sufficient for GLF-BLK-047.

**Exit condition for this planning task:** owner/orchestrator accepts the plan handoff. GLF-BLK-047 itself remains Proposed until the exact artifact, operational procedure and isolated restore evidence gates are satisfied.
