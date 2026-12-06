# Backup and Restore Verification Plan

**Status:** mandatory acceptance plan before declaring backup/recovery production-ready.
**Owner:** WS08; each data domain remains accountable for its export/restore semantics. Mother Console is an operator client, not the owner of all data.

> **MVP backup decisions:** See [ADR-0007 decisions 19–22](adr/0007-core-server-bridge-security-release-decisions.md): provider-agnostic adapters; Yandex Disk first and Google Drive next; daily + manual + pre-critical-operation snapshots; initial 7–14 recent versions; measured RPO/RTO rather than unverified promises. All cloud backups are client-side encrypted.

## Ownership

- Mobile/Desktop own personal local data exports and device-local restore.
- Mother owns server-side authoritative data and recovery point policy.
- Mother Console initiates and monitors authorized Mother backup/restore operations.
- Agent stores only bounded task artifacts/cache; it is not a backup authority for Mother or personal memory.
- WS03 defines memory meaning, classification, retention and deletion. WS07 defines replication/reconnect delivery. WS08 defines backup, integrity, retention and restore.

## Backup manifest requirements

Every backup set records:
- backup ID, schema version, source product/domain and source instance;
- creation time, completion time, data range and full/incremental relationship;
- encryption algorithm/version and key-wrapping metadata (never plaintext key);
- object inventory, sizes, hashes and chunk references;
- application/database schema versions and required migration chain;
- retention/expiry policy and storage location identifier;
- integrity/signature metadata and restore compatibility range.

A successful upload is not a successful backup until inventory, hashes and completion metadata are verified.

## Restore protocol

1. Select a backup and verify its provenance, signature, completeness and integrity.
2. Restore into an isolated clean target or temporary namespace; never overwrite the only live copy during validation.
3. Verify schema compatibility and apply migrations in a controlled sequence.
4. Validate referential integrity, object hashes, event sequence and domain invariants.
5. For WS04 tasks, verify idempotency and state/attempt reconciliation.
6. For WS15 ledger data, verify balanced postings, immutable history and projection rebuild; never restore only a cached balance.
7. Compare restored counts/checksums and expected recovery point with the backup manifest.
8. Promote restored state only after explicit operator approval and a successful smoke test.
9. Record restore evidence, duration, errors, data-loss window and operator identity.

## Required test scenarios

- Full backup and clean restore on a new device/host.
- Incremental chain restore with a missing/corrupt chunk (must fail safely).
- Wrong passphrase/key or unavailable recovery key (no partial plaintext exposure).
- Tampered manifest, object hash mismatch and signature failure.
- Interrupted backup/upload and restart/resume.
- Schema migration from previous supported version.
- Restore while tasks are pending/running; reconcile without duplicate side effects.
- Ledger restore with balanced postings and rebuilt projections.
- Retention expiry and deletion propagation.
- Restore to a different supported OS/architecture where portability is claimed.

## Metrics and exit gates

The owner-approved initial server recovery targets are **RPO ≤24 hours** and **RTO ≤8 hours**. They are engineering targets, not verified guarantees. Report backup duration, restore duration, bytes transferred, compression ratio, CPU/RAM peak, integrity failures, restore success rate and measured recovery point/time. Representative data volumes and the owner's actual computer must be used in clean-environment restore drills; record achieved values and any gap against target. Do not claim a backup is valid based only on file existence or successful upload.

Each supported product/domain needs automated fixtures plus a documented clean-environment restore drill before production status.


## P0 foundation and secret lifecycle additions

Backup/recovery is a P0 architecture and data-integrity requirement. Each product/domain may phase its production implementation, but no included durable domain may be declared production-ready without a clean-environment restore drill.

Additional requirements:
- User consent and clear scope for personal-data backup/export.
- Portable documented export where feasible.
- Append-only restore audit containing actor, source snapshot, target, result and timestamp.
- Long-lived private keys are normally regenerated/re-enrolled, not copied into backup.
- Session credentials are revoked/reissued after restore.
- VPN credentials/configuration require separate device-bound secret handling; reusable private keys must never appear in plaintext.
- Any recoverable secret requires separately protected, versioned key wrapping and explicit consent.
- Ledger recovery verifies immutable postings, idempotency uniqueness, accounting invariants and rebuilt balance projections; restoring a balance value alone is insufficient.

See ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md for the reconciled P0 sequence and domain authority.

## Owner-approved Stage 1 recovery inventory — 2026-12-06

- Back up authoritative PostgreSQL records, server operation/audit journals, memory source records, versioned configuration, module manifests and model configuration/manifests.
- Treat embeddings and vector indexes as rebuildable derived data; restore source records first and rebuild indexes afterward.
- Keep model weights out of routine backups by default; re-download only from allowlisted sources and verify immutable digests/licenses.
- Keep Android's local credential vault device-local. A vault export is a separate owner-initiated encrypted export with its own recovery material; never copy raw passwords or private keys into the server backup.
- Preserve pending client outbox operations on their originating device until durable ACK or terminal rejection. After device restore, reauthenticate and reconcile by operation ID/idempotency key before retrying any side effect.
- The initial RPO/RTO targets are RPO ≤24 hours and RTO ≤8 hours for the owner-operated server; only measured restore drills can establish achieved performance.

## Owner-approved backup coverage and cadence

The target RRS backup inventory includes source code, authoritative databases, shared Mother memory and knowledge metadata, versioned configuration, documentation, approved agent definitions/settings and required domain metadata. Each domain owner must define export semantics and data classification; secrets and private keys are never copied in plaintext.

- Run backups on a documented schedule and before material changes such as migrations, upgrades, policy/configuration changes and releases.
- Target two independent copies: one under owner control on the self-hosted server and one in a free cloud destination selected only after security, privacy, encryption, portability, retention and terms-of-service review. This target does not approve a particular provider or waive the requirement for a tested restore.
- Verify both copies' manifests, hashes, signatures and completeness; monitor freshness and alert on missed or invalid backup runs.
- Perform periodic clean-environment restore drills and test rollback before installing a new application version. A successful upload or the presence of a backup file is not proof of recoverability.
- Mother may diagnose and prepare recovery, but promotion of restored state over a live authoritative environment requires explicit operator/owner approval under the restore protocol.

This policy does not turn backup into synchronization. The server-authoritative memory change feed and the manual file-transfer rule are specified in `LOCAL_FIRST_SYNC_SEMANTICS.md`.
\n\n## Local destinations and retention — owner decisions (ADR-0008)\n\n- Primary local backup destination is an application-managed protected user-data folder with a visible path. Owner-selected additional destinations (external volume, removable drive or NAS) are optional.\n- Validate availability, permissions, free space and integrity before writing. If an additional destination is unavailable, continue the primary backup where possible and notify the owner explicitly; never silently skip it.\n- MVP target: 14 automatic daily snapshots plus 3–5 bounded manual snapshots. Manual snapshots are not removed by routine automatic rotation.\n- A storage governor monitors total use/free space, warns around 85–90% usage, rotates oldest automatic snapshots first and requires warning/confirmation before removing older manual snapshots. Preserve at least one verified recovery point.\n- Test restores are required; snapshot count alone is not evidence of recoverability.\n