# Android local SQLite storage inventory

- **Status:** source-backed inventory for Issue #518; no production database migration is authorized by this document.
- **Scope:** Android application source at the current repository revision.
- **Backup policy:** `AndroidManifest.xml` sets `android:allowBackup="false"`.
- **Database technology:** the inspected application stores use Android `SQLiteOpenHelper`; no Room database is used by these stores.
- **Encryption status:** neither inspected production store currently uses SQLCipher. The isolated SQLCipher POC in Issue #612 / PR #621 is not a production dependency.

## Confirmed stores

### 1. Private notes

| Property | Current implementation |
|---|---|
| File | `glafira_private_notes.db` |
| Owner | `PrivateNotesStore`, instantiated by `MainActivity` |
| Schema | Version 1 |
| Tables | `private_notes` |
| Data | `id`, plaintext `title`, plaintext `body`, `created_at`, `updated_at` |
| Model | `PrivateNote(id, title, body, createdAt, updatedAt)` |
| Access | Local CRUD only; the store's source comment explicitly excludes Bridge, outbox, backup and network integration |
| Upgrade/corruption behavior | `onUpgrade` throws for every version change. No custom `DatabaseErrorHandler` is supplied by this helper. |

**Classification:** HIGH sensitivity. Note title and body are user-authored private content, stored as ordinary SQLite TEXT. The records are not reconstructable from Core Lite and must not be discarded during encryption or recovery.

**Migration constraints:** preserve every note ID, title, body and timestamp; verify the copied content before switching the application to the encrypted file. Retain the original plaintext database until encrypted-copy integrity and application reopen tests pass. A missing/invalidated Keystore wrapping key or corrupt encrypted file must fail closed; it must not create an empty replacement that looks like a successful recovery.

### 2. Durable outbox and shared-data cache

| Property | Current implementation |
|---|---|
| Default file | `glafira_android_outbox.db` |
| Owner | `OutboxStore`; instantiated by `OutboxSyncRuntime` and used by `MainActivity` for shared-cache binding/read operations |
| Schema | Version 8 |
| SQLite configuration | Foreign-key enforcement enabled |
| Corruption handling | Custom handler throws `OutboxDatabaseCorruptException` and explicitly preserves the original database files |
| Downgrade | Explicitly rejected |

The database contains several related data classes; it is not just a queue:

| Table | Stored information | Classification / recovery note |
|---|---|---|
| `outbox_operations` | Operation IDs, idempotency keys, owner/device/session IDs, domain and aggregate IDs, operation type/schema, payload BLOB, payload hash, version/sequence metadata, timestamps, correlation/causation IDs, retry counters and fingerprints | HIGH. The BLOB is canonical JSON, not ciphertext. It can contain user/project/task operation content and must be preserved exactly until durable acknowledgement/reconciliation. |
| `outbox_identity_history` | Operation ID, idempotency key, fingerprint and expiry | Sensitive operational metadata. Preserves deduplication after an operation leaves the active queue; the implementation retains identities for the 90-day horizon. |
| `outbox_quarantine` | Rejected/quarantined operation rows plus reason and quarantine timestamp | HIGH. It may retain the original payload BLOB; do not omit it from encryption migration. |
| `sync_metadata` | Legacy numeric sync cursor | Integrity-critical metadata; keep transactionally aligned with cached records. |
| `shared_entity_cache` | Project/task entity payload JSON, version, update time and sync sequence | HIGH. Payload JSON is stored as plaintext TEXT. Server-resynchronizable only when Core Lite is reachable; offline availability and version ordering still matter. |
| `sync_tombstone_cache` | Project/task deletion markers, versions and sync sequences | Integrity-critical. Dropping tombstones can resurrect stale records. |
| `sync_shared_cache_binding` | Pairing/cache binding | Sensitive authorization-context metadata; cache contents are cleared when the binding changes. |
| `sync_domain_metadata` | Opaque per-domain cursor and applied sequence | Integrity-critical synchronization state. |
| `sync_paged_snapshot_metadata` | Staged snapshot identity, expiry, watermarks, feed generation and cursors | Integrity-critical migration/sync state. |
| `sync_paged_snapshot_entities` | Staged project/task payload JSON and versions | HIGH; plaintext cached content. |
| `sync_paged_snapshot_tombstones` | Staged tombstones and sequence metadata | Integrity-critical; preserve to prevent stale resurrection. |

The outbox payload is serialized as canonical UTF-8 JSON inside a BLOB. `OutboxOperation` performs structural validation and rejects several credential-like key/value patterns, but this is not encryption and is not a guarantee that all user or business content is non-sensitive.

**Migration constraints:** preserve active operations, retry state, idempotency history, quarantined operations, shared-cache binding, cursors, live cache rows, tombstones and staged snapshot state. A migration must be atomic and restart-safe. Verify table row counts, operation fingerprints/payload hashes, cache/tombstone identities and SQLite integrity before changing the active database path. Do not automatically replay uncertain operations after migration or corruption.

## Related storage outside SQLite

- `OwnerContextStore` uses Android `SharedPreferences` for the authenticated owner-scope identifier and related local context. It is not a third SQLite database.
- Device identity/signing material is managed separately by the Android device identity boundary; it must not be moved into the SQLCipher database as exportable plaintext key material.
- The manifest disables Android Auto Backup. This does not replace an explicit, tested export/recovery policy for user data.

## Reuse-first implementation direction

1. Keep the two databases separate; they have different retention, recovery and availability semantics.
2. Evaluate the pinned SQLCipher Android Community artifact from the isolated POC before production adoption. Do not add a second custom encryption layer or custom cipher format.
3. Generate an independent random database key per database and wrap it with a non-exportable Android Keystore key using the reviewed Tink/Keystore boundary. Never store the raw SQLCipher key or a private keyset in ordinary preferences.
4. Implement a staged plaintext-to-encrypted migration with source preservation, integrity verification, crash/interruption recovery and an explicit finalization point. Do not delete the source as part of the first copy attempt.
5. On key invalidation, missing Keystore material or integrity failure, stop and expose a recoverable error. Never silently create a new empty database or overwrite the original.
6. Measure startup, CRUD, outbox admission, sync/cache reads and storage overhead on the reference Realme 8i before enabling production migration.

## Evidence boundary

This inventory describes the source schema and call sites. It does not claim that SQLCipher or Tink has been integrated into the production app, that the encrypted migration has been implemented, or that performance has been measured. Those remain separate acceptance gates in Issue #518, the SQLCipher POC (#612) and the E2EE component task (#591).
