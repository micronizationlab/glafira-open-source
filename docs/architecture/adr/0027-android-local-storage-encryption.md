# ADR-0027 — Android local database encryption design

- **Status:** Proposed — design phase only; production dependency and migration are not approved
- **Date:** 2026-12-14
- **Related:** Issue #518; ADR-0022 (Android Compose); Stage 1 local-data and outbox contracts

## Context and current inventory

The Android app owns two SQLite databases. They are local client state, not a second Mother Core authority.

| Database | Current tables / data | Sensitivity and recovery class |
|---|---|---|
| `glafira_private_notes.db` (schema v1) | `private_notes`: title, body, created/updated timestamps | High confidentiality; owner-created, device-local and not reconstructable from the server. |
| `glafira_android_outbox.db` (schema v8) | `outbox_operations`, `outbox_identity_history`, `outbox_quarantine`; `sync_metadata`, `sync_domain_metadata`, `sync_shared_cache_binding`; `shared_entity_cache`, `sync_tombstone_cache`; paged-snapshot metadata, entities and tombstones | High integrity and high confidentiality. Pending operations, payloads, identity/idempotency history and quarantine are not safely reconstructable; shared entity cache and cursors are reconstructable only through an authorized full sync. |

The outbox schema stores operation payloads, owner/device/session identifiers, idempotency keys and fingerprints, expiry/retry metadata, cached entity JSON, opaque cursors, tombstones and staged snapshot state. It is durable client state; it does not make the Android device authoritative for shared projects or tasks.

Adjacent stores are not SQLite and must not be conflated with database encryption:

- `BridgeConnectionStore` SharedPreferences contain only the HTTPS endpoint, certificate pin and device ID; the code explicitly excludes bearer tokens.
- `OwnerContextStore` SharedPreferences contain an opaque authenticated owner-scope ID, not a bearer token.
- `DeviceIdentityStore` stores the installation ID in preferences and the Ed25519 private identity in Android Keystore.
- Device-session bearer tokens remain memory-only.
- `AndroidManifest.xml` currently sets `android:allowBackup="false"`; there is no Android Auto Backup recovery path for these databases.

The current `PrivateNotesStore` and `OutboxStore` use platform `SQLiteOpenHelper`. The outbox corruption handler deliberately throws instead of allowing SQLite to delete the durable queue. The encryption migration must preserve that fail-closed/no-data-loss behavior.

## Candidate evaluation

### Preferred production candidate: SQLCipher for Android Community 4.21.0

Use the maintained `net.zetetic:sqlcipher-android:4.21.0` Community AAR as the leading candidate for the production POC.

Evidence checked on 2026-12-14:

- 4.21.0 is the current stable 4.x Android release; the separate 5.0.0-rc is explicitly a pre-release and is excluded.
- Upstream Android source supports API 23+ and publishes `armeabi-v7a`, `arm64-v8a`, `x86` and `x86_64`.
- The 4.21.0 Android module declares `compileSdkVersion 36`, `targetSdkVersion 36`, `minSdkVersion 23`, and `androidx.sqlite:sqlite:2.7.0`. Its published Maven metadata also declares Kotlin stdlib 2.2.10.
- The Community edition is published as an AAR from Maven Central. Zetetic documents a BSD-style Community license and requires the license grant/attribution to be reproduced in the app UI or user-accessible materials.
- SQLCipher encrypts database pages and provides authenticated integrity checks; the SQLCipher API documents `sqlcipher_export()` for copying a plaintext SQLite database, its schema and data into an encrypted database.

**Toolchain compatibility is a real gate, not assumed.** The current app baseline is compile/target SDK 35, min SDK 26, AGP 8.7.3 and Gradle 8.9; the accepted Compose branch pins Kotlin 2.0.21. SQLCipher 4.21.0 is built for compile/target SDK 36 and brings Kotlin stdlib 2.2.10 plus AndroidX SQLite 2.7.0. Android's API 36 setup requires AGP 8.9.0-rc01 or newer; the stable AGP compatibility table lists 8.9.1 for API 36, with Gradle 8.11.1 required by AGP 8.9. Therefore 4.21.0 must not be added to the current app until a separate compatibility POC proves the aligned toolchain and all four ABIs. The app may keep targetSdk 35 during a compileSdk-only POC; targetSdk 36 behavior changes are a separate decision.

The 4.17.0 Android artifact has a smaller toolchain footprint (compile SDK 34, AndroidX SQLite 2.6.2, no declared Kotlin stdlib dependency), but it predates the 4.19.0 maintenance release that fixed two low-risk security issues. It is not selected as a production fallback merely to avoid a toolchain update.

### Narrow alternative: field-level Tink AEAD

Encrypting selected note/outbox columns with Tink while retaining platform SQLite would avoid a native SQLCipher dependency, but it would not encrypt every database page, free page, schema record, WAL, SHM or rollback journal. It also complicates indexing, migration and atomicity across the outbox's many tables. It is useful for application-level payload/envelope encryption, not a substitute for full database-at-rest encryption. Android app-private storage/OS file-based encryption remains a defense-in-depth layer, not a replacement for database encryption while a device is unlocked.

**Decision:** carry SQLCipher 4.21.0 forward to an isolated compatibility and performance POC. Do not add it to the production dependency graph in this ADR. Do not use SQLCipher 5.0.0-rc.

## Proposed key lifecycle

1. Generate an independent random 256-bit database key using the platform cryptographic RNG. Do not derive it from a password, device ID, signing key or Bridge session.
2. Wrap that database key with a separate non-exportable AES-GCM key generated in Android Keystore. Use a versioned envelope with a fresh IV and authenticated additional data binding the database name, key version and schema version.
3. Persist only the wrapped envelope and non-secret metadata in app-private credential-encrypted storage excluded from backup. Do not put the raw database key in SharedPreferences, files, intents, logs, analytics, crash reports or the outbox.
4. Keep the unwrapped database key only for the lifetime of an open database handle; clear mutable byte arrays on close on a best-effort basis. The Ed25519 device identity remains a separate signing-only key.
5. Do not assume every device provides StrongBox or hardware-backed AES. Record the actual Keystore security level where the platform exposes it; do not silently downgrade or claim hardware backing without evidence.
6. Database access must wait until credential-encrypted app storage is available after device unlock. No direct-boot access to private notes or outbox is introduced.

## Migration and failure invariants

Migration is a separate, restartable coordinator; it must run before either `SQLiteOpenHelper` can create or open an empty replacement database.

1. Acquire a process-wide and file-level migration lock; stop outbox workers and all database handles.
2. Classify the source database as known plaintext SQLite, known supported SQLCipher, missing, or unknown/corrupt. Unknown/corrupt is a hard stop; never interpret it as an empty database.
3. For WAL databases, require a successful checkpoint and exclusive access. A busy writer, incomplete checkpoint or unreadable sidecar aborts without modifying the source.
4. Create a temporary encrypted database in the same app-private directory. Export schema and rows using SQLCipher's supported plaintext-to-encrypted export path; preserve user_version, indexes, constraints and all table families.
5. Reopen the temporary database using the wrapped key; run SQLCipher cipher/integrity checks and SQLite integrity/foreign-key checks; compare table counts and deterministic per-table row digests; verify outbox operation IDs, idempotency identities, expiry values, cursors, tombstones and staged snapshot state.
6. Flush and atomically replace only after every check passes. Keep the original plaintext database and sidecars untouched until the encrypted database has been reopened successfully and the migration journal records completion.
7. On interruption, retry from the journal without treating the temporary file as authoritative. Never delete the source because a temporary file exists.
8. After successful cutover, remove plaintext source, WAL, SHM and journal files as best-effort cleanup. Flash storage wear levelling means file deletion cannot guarantee physical erasure of historical plaintext blocks; do not claim otherwise.

### Key invalidation, corruption, reinstall and re-enrollment

- Missing, invalidated or unrecoverable Keystore wrapping keys cause a fail-closed state. Preserve the encrypted database and report that local data is unavailable; do not create a new empty database or delete the original.
- A corrupt database is quarantined for diagnosis with its original files preserved. No silent reset, automatic repair that discards rows, or outbox replay is permitted.
- Android backup is currently disabled and no cloud key escrow is allowed. A Keystore key is device-bound; reinstall, device loss or migration to a new device may make the existing encrypted database unrecoverable.
- The current project has no owner-controlled offline recovery/export format for these databases. Therefore the recovery/re-enrollment policy for private notes and unacknowledged outbox operations remains an explicit unresolved gate. A future owner-authorized offline recovery design must be separate; it must not export Keystore private keys or introduce cloud escrow.
- Re-enrollment must not silently attach an old database to a new device identity or owner scope. Device identity, owner scope, database key and outbox identity history remain distinct.

## POC and device benchmark gate

No performance result is claimed in this ADR. The reference Realme 8i (4 GB RAM) is not available to this CI session, so the required physical-device measurements remain pending.

The POC must compare the current platform SQLite build with the SQLCipher candidate on the same device, OS build and dataset:

- Cold process start and first database open; warm open and close.
- Note create/read/update/delete latency, with p50/p95 and 1/100/1,000-note datasets.
- Outbox enqueue, claim, acknowledgement, quarantine and 100-item sync transaction latency.
- Shared-cache snapshot application and cursor/tombstone transaction latency.
- Database plus WAL/SHM/journal storage size; peak RSS and CPU time during migration and sync.
- All tests repeated after device restart and while the device is locked/unlocked according to the proposed policy.

POC acceptance additionally requires all four published ABIs to resolve, exact dependency/license/provenance records, compileSdk/AGP/Gradle/Kotlin alignment, wrong-key/corruption tests, migration interruption at every stage, key invalidation tests, and proof that the original plaintext database remains intact on every failed migration path.

## Alternatives rejected

- **SQLCipher 5.0.0-rc:** pre-release with major format/API changes; not suitable for production selection.
- **Older 4.17.0 solely to avoid toolchain alignment:** predates later 4.19.0 security maintenance; not accepted as a production shortcut.
- **Tink field encryption as the only storage control:** does not protect complete SQLite files and sidecars.
- **OS file-based encryption alone:** useful defense-in-depth but does not meet the app-level database-encryption requirement while unlocked.
- **Cloud key escrow or silent re-enrollment:** rejected by the local-only Stage 1 data boundary and owner-controlled identity model.

## Scope and status

This ADR proposes a candidate and a safe POC plan only. It does not add a dependency, alter Gradle files, migrate either database, change backup policy, implement a key wrapper, or delete data. Production adoption requires a separate implementation task after the design, toolchain compatibility, recovery policy and Realme 8i benchmark are reviewed.
