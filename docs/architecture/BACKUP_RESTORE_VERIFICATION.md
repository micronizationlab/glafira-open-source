# Backup and Restore Verification Plan

**Status:** mandatory acceptance plan before declaring backup/recovery production-ready.
**Owner:** WS08. Each data domain remains accountable for its export/restore semantics.
**Stage 1 authority:** Windows Core Lite + SQLite. **Stage 2 authority:** full Mother Core + PostgreSQL.

> **Current backup decisions:** ADR-0008 decisions 44–45 govern the local backup destination and retention: an application-managed protected user-data directory, optional owner-selected additional destinations, 14 automatic daily snapshots, 3–5 manual snapshots, a storage governor, and preservation of at least one verified recovery point. No cloud provider is selected as a Stage 1 dependency. Any cloud backup requires a separate owner decision, provider/privacy/security review and client-side encryption. ADR-0010–ADR-0016 supersede the conflicting server-hosted Mother/PostgreSQL Stage 1 inventory in older ADR-0007/0008 text.

## Ownership and authority

- **Stage 1 Core Lite** owns backup and restore of shared authoritative SQLite data on the Windows host: shared domain records, task/operation journal, durable receipts, tombstones, owner/device registry, versioned configuration and required schema/migration metadata.
- **Server Desktop** provides the local owner/operator UI and may supervise Core Lite shutdown/startup for a consistent updater snapshot. It is not a separate backup authority.
- **Android** owns device-local data and its protected credential vault. A vault export is a separate owner-initiated encrypted export with its own recovery material; private keys and session credentials are not copied into the Core Lite backup.
- **Stage 2 Mother Core** owns server-side authoritative PostgreSQL backups after the Stage 2 migration. PostgreSQL is not a Stage 1 backup dependency.
- **Mother Console** is not a separate Stage 1 application; approved administration functions are integrated into Server Desktop.
- Synchronization/reconnect and backup/restore are separate systems. A sync replica or client cache is not a backup.

## Backup manifest requirements

Every backup set records:
- backup ID, schema version, source product/domain and source instance;
- creation time, completion time, data range and full/incremental relationship;
- encryption algorithm/version and key-wrapping metadata (never plaintext key);
- object inventory, sizes, hashes and chunk references;
- application/database schema versions and required migration chain;
- retention/expiry policy and storage location identifier;
- integrity/signature metadata and restore compatibility range.

A successful file write or upload is not a successful backup until inventory, hashes and completion metadata are verified.

## Stage 1 backup and updater snapshot protocol

1. Check that the destination is available, writable, has sufficient free space and is not the live database directory.
2. For a Core Lite updater/migration snapshot, stop Core Lite cleanly and confirm the process has exited before copying the SQLite database and associated required state. Do not copy a live SQLite database with an ad hoc file copy.
3. Create a manifest and integrity hashes; verify the snapshot can be opened and passes SQLite integrity checks before allowing the update to proceed.
4. Keep the snapshot associated with the exact application/Core Lite version and schema version it protects.
5. Apply the update/migration only after the verified snapshot exists.
6. If the update fails, stop the new Core Lite process, restore the exact pre-update database snapshot and matching prior application binary, then start the prior version and verify readiness. Never run an older binary against a database migrated by a newer version.
7. Retain the verified pre-update snapshot until the upgraded Core Lite has passed its acceptance window and a later verified backup exists.
8. Record the snapshot, update, restore/rollback outcome, integrity results, duration and operator identity.

**Release gate:** binary rollback is permitted only with the matching verified database snapshot. A failed/missing snapshot blocks a schema-changing update. A database backup is not proof of updater rollback until a clean restore drill passes.

## Restore protocol

1. Select a backup and verify its provenance, signature, completeness and integrity.
2. Restore into an isolated clean target or temporary namespace; never overwrite the only live copy during validation.
3. Verify schema compatibility and apply migrations in a controlled sequence.
4. Validate referential integrity, object hashes, event sequence and domain invariants.
5. For WS04 tasks, verify idempotency and state/attempt reconciliation.
6. For any future ledger domain, verify balanced postings, immutable history and projection rebuild; never restore only a cached balance.
7. Compare restored counts/checksums and expected recovery point with the backup manifest.
8. Promote restored state only after explicit operator approval and a successful smoke test.
9. Record restore evidence, duration, errors, data-loss window and operator identity.

## Required test scenarios

- Full Core Lite SQLite backup and clean restore on a new Windows host/user-data directory.
- Consistent pre-update snapshot, successful migration, failed migration rollback and matching-binary restore.
- Interrupted backup and process restart; no partial snapshot is marked complete.
- Corrupt database, missing/corrupt chunk, tampered manifest, hash mismatch and signature failure (all fail safely).
- Wrong passphrase/key or unavailable recovery key (no partial plaintext exposure).
- Schema migration from each supported prior version.
- Restore while tasks are pending/running; reconcile without duplicate side effects.
- Retention expiry and deletion propagation; never remove the only verified recovery point.
- Android local vault export/restore as a separate owner-initiated flow; verify private keys are re-enrolled rather than copied.
- Stage 2 PostgreSQL restore is tested separately after that runtime is introduced; it is not evidence for Stage 1 SQLite recovery.

## Metrics and exit gates

The owner-approved initial recovery targets are **RPO ≤24 hours** and **RTO ≤8 hours** for the owner-operated Stage 1 Windows host and subsequent Stage 2 Mother deployment. They are engineering targets, not verified guarantees. Report backup duration, restore duration, bytes transferred, compression ratio, CPU/RAM peak, integrity failures, restore success rate and measured recovery point/time. Use representative data volumes and the owner's actual computer in clean-environment restore drills; record achieved values and any gap against target.

Each supported product/domain needs automated fixtures plus a documented clean-environment restore drill before production status. Do not claim a backup is valid based only on file existence or successful upload.

## Privacy and secret lifecycle

- User consent and clear scope are required for personal-data backup/export.
- Provide portable documented export where feasible.
- Append-only restore audit records actor, source snapshot, target, result and timestamp.
- Long-lived private keys are normally regenerated/re-enrolled, not copied into backup.
- Session credentials are revoked/reissued after restore.
- VPN credentials/configuration require separate device-bound secret handling; reusable private keys never appear in plaintext.
- Any recoverable secret requires separately protected, versioned key wrapping and explicit consent.
- Logs and manifests never contain plaintext passwords, bearer tokens, private keys or recovery material.

## Stage 1 recovery inventory

Back up:
- the authoritative Core Lite SQLite database and its schema/migration version;
- task/operation journal, receipts, idempotency outcomes, tombstones and quarantine metadata;
- shared memory/project source records and versioned configuration that actually exist in Core Lite;
- required Core Lite application/runtime manifests and restore metadata.

Do not include:
- Android's device-local credential vault or private keys in the Windows Core Lite snapshot;
- model weights (Stage 1 has no required model runtime);
- rebuildable indexes or caches as authoritative data;
- pending Android outbox records in the Core Lite snapshot before they are acknowledged. Those remain on their originating device until durable ACK or terminal rejection and are reconciled by original operation ID/idempotency key after reauthentication.

After Stage 2 migration, extend the inventory to PostgreSQL authoritative records, server operation/audit journals, memory source records, model configuration/manifests and other Mother-owned domains. Embeddings/vector indexes remain derived data and are rebuilt from source records.

## Destinations, cadence and retention

- Primary Stage 1 destination is an application-managed protected user-data folder with a visible path.
- Owner-selected additional destinations such as another volume, removable drive or NAS are optional. Validate availability, permissions, free space and integrity before writing.
- If an additional destination is unavailable, continue the primary backup where possible and notify the owner explicitly; never silently skip a requested destination.
- Retain 14 automatic daily snapshots and 3–5 bounded manual snapshots. Manual snapshots are not removed by routine automatic rotation.
- A storage governor monitors total use/free space, warns around 85–90% usage, rotates oldest automatic snapshots first and requires warning/confirmation before removing older manual snapshots. Preserve at least one verified recovery point.
- No cloud provider or automatic cloud synchronization is selected for Stage 1. Any later cloud copy is opt-in, client-side encrypted and subject to separate provider, privacy, portability, retention and terms-of-service review.
- Run backups on a documented schedule and before material changes such as migrations, upgrades, policy/configuration changes and releases.

This policy does not turn backup into synchronization. See [ADR-0008](adr/0008-privacy-backup-remote-access-and-contribution-governance.md), [ADR-0011](adr/0011-core-lite-profile.md), [ADR-0012](adr/0012-offline-sync-protocol.md), [ADR-0015](adr/0015-temporary-component-policy.md), [Product Topology](PRODUCT_TOPOLOGY.md) and [Local-First Sync Semantics](LOCAL_FIRST_SYNC_SEMANTICS.md).
