# Android encrypted-at-rest storage evaluation — Issue #518
**Status:** design/evidence only; no production dependency, schema, key or migration is approved
**Date:** 2026-12-14
**Scope:** private notes, durable outbox, quarantine and permitted shared cache on Android
## Executive result
The first candidate worth a controlled device POC is **SQLCipher for Android Community Edition 4.21.0**, not the deprecated `android-database-sqlcipher` artifact. The current maintained artifact is `net.zetetic:sqlcipher-android:4.21.0`; its vendor integration currently pairs it with `androidx.sqlite:sqlite:2.7.0`. The upstream describes support for API 23+ and `armeabi-v7a`, `x86`, `x86_64` and `arm64-v8a`. This covers the app's current minSdk 26 and common Android ABIs, but the exact artifact's packaged native ABI contents still need inspection in the POC. [Vendor integration](https://www.zetetic.net/sqlcipher/sqlcipher-for-android-community/) · [Upstream repository](https://github.com/sqlcipher/sqlcipher-android) · [Maven metadata](https://central.sonatype.com/artifact/net.zetetic/sqlcipher-android)
**Important legal finding:** do not classify this Community Edition as Apache-2.0. The upstream license is a custom BSD-style Zetetic license with attribution/notice conditions and a no-endorsement clause; it is not a conventional SPDX `BSD-3-Clause` grant based solely on the short description. Binary redistribution notice obligations and the exact license text must be reviewed before adoption. Commercial/FIPS editions are separate offerings and are not implied by Community Edition. [Upstream license](https://github.com/sqlcipher/sqlcipher-android/blob/master/LICENSE) · [Vendor Community Edition page](https://www.zetetic.net/sqlcipher/sqlcipher-for-android-community/)
No dependency is added by this PR. SQLCipher is a candidate, not a selected production dependency.
## Verified storage inventory
| Store / table | Data class | Reconstructability | Required protection |
|---|---|---|---|
| `glafira_private_notes.db` / `private_notes.title`, `body` | Confidential owner-authored content | Not reconstructable | Encrypt content and protect metadata that reveals meaning |
| `glafira_android_outbox.db` / `outbox_operations.payload` | Confidential operation payload; may contain user-authored data | Not safely reconstructable until authoritative receipt/reconciliation | Encrypt payload and prevent plaintext in retry/diagnostic paths |
| `outbox_quarantine` | Same payload sensitivity as source operation plus terminal diagnostic code | Not safely reconstructable | Same encryption boundary as primary outbox; never leave copied payload plaintext |
| `shared_entity_cache.payload_json` | Sensitive copy of Core Lite-authoritative project/task data | Reconstructable from authority, but sensitive while cached | Encrypt or clear/invalidate on owner/pairing change |
| `paged_snapshot_entities.payload_json` | Sensitive cached snapshot payload | Reconstructable | Same as shared entity cache |
| `outbox_identity_history` | Operation/idempotency IDs and content fingerprint, no payload | Reconstructable only to limited extent | Assess linkability; avoid low-entropy content hashes |
| Sync cursor, tombstones, retry counters, timestamps, routing metadata | Operational metadata; identifiers can remain linkable | Mostly reconstructable | Minimize and classify; do not assume harmless because payload is encrypted |
The verified inventory in Issue #518 identifies two SQLiteOpenHelper databases: `PrivateNotesStore` (schema v1) and `OutboxStore` (schema v8). DeviceIdentityStore currently uses Android Keystore for a non-exportable Ed25519 signing identity. That identity is **signing-only** and is not an AES database key. `android:allowBackup=false` is not encryption and does not protect copied files or same-profile compromise.
The storage boundary must include SQLite database files, WAL, rollback journals, shared-memory files, temporary files, quarantine copies and any export/backup path. Encrypting only the primary outbox payload while leaving quarantine or snapshot payloads plaintext is not acceptable.
## Reusable implementation options
### A. Whole-database SQLCipher — preferred POC candidate
Use the maintained `sqlcipher-android` artifact, not the deprecated `android-database-sqlcipher` library. Whole-database encryption provides the simplest complete boundary for database pages and reduces the risk of missing a sensitive table/column. It also naturally covers primary and quarantine payloads within the same encrypted DB.
Candidate dependency graph from current vendor instructions:
- `net.zetetic:sqlcipher-android:4.21.0`
- `androidx.sqlite:sqlite:2.7.0`
The actual resolved Gradle graph, AAR checksums, native ABI contents, transitive notices, vulnerability state and license texts must be captured by CI before selection. SQLCipher's Community Edition license is a custom BSD-style license; legal distribution review is mandatory. Do not copy the old deprecated artifact's license or support statements onto the new artifact.
**Key boundary:** generate an independent random database key. Wrap it with an Android Keystore AES-GCM key (non-exportable, device-bound); never derive it from the Ed25519 signing key or store the raw database key in ordinary SharedPreferences, QR payloads, logs or backup metadata. Decide separately how an owner-authorized backup/re-enrollment flow restores data on a replacement device. Android Keystore wrapping alone is not portable across a replacement device.
**Risks:** migration is all-or-nothing and must handle two separate databases; database open must fail closed if key material is unavailable; SQLCipher initialization must precede any database access; key invalidation cannot silently create an empty replacement database. Measure native library/APK size and device performance.
### B. Per-record AEAD — narrower alternative
Encrypt selected content columns before SQLite writes using an independently generated AES-GCM data key protected by Android Keystore. This can reduce the encryption work for reconstructable cache data, but it leaves schema, row counts, timing, IDs and unencrypted metadata visible. It is easy to miss secondary copies: quarantine, paged snapshots, retry records, temporary serialization and diagnostics. It also requires authenticated context binding (table/domain, record ID, schema version, owner/device scope) and nonce uniqueness.
This is not a drop-in database encryption replacement. It requires a complete data-flow audit and stronger regression tests for every payload path.
### C. Hybrid — not the default
Encrypt private notes and confidential outbox payloads while leaving selected cache or routing fields plaintext. This can be justified only if benchmarks show whole-database SQLCipher is unacceptable and a documented data classification proves exactly which metadata may remain clear. The owner inventory already identifies linkable owner/device/session and aggregate IDs, so the hybrid design must not call those fields anonymous. Encrypting the outbox primary table but not quarantine is explicitly rejected.
## Key lifecycle and failure policy
1. Create a random database key only during an owner-authorized enrollment/migration operation.
2. Protect it using a dedicated Android Keystore AES-GCM wrapping key with explicit alias/version metadata. Keep signing identity and encryption key purposes separate.
3. Define behavior for device lock, key invalidation, uninstall/reinstall, device replacement, re-enrollment, owner/pairing change, backup and restore before enabling encryption.
4. On missing/invalid key, wrong authentication tag, unsupported format, or corrupt database: fail closed, preserve original bytes, and show a stable recovery state. Never silently create an empty database or overwrite the original.
5. Migration must copy into a new encrypted target, verify schema, row counts, operation identities, payload hashes and decryptability, run consistency checks, and only then atomically switch the active store. Keep the plaintext source intact until a verified backup and owner-approved commit point.
6. Test interruption at every copy/verification/switch boundary. Rollback must reopen the original database without losing pending operations or quarantine.
7. Define a separate owner-authorized recovery envelope for a replacement device. A Keystore-wrapped key alone is not a recovery plan. No cloud escrow or automatic key upload is in scope.
## POC and benchmark plan
Reference device: Realme 8i, 4 GB RAM (as specified in Issue #518).
Measure baseline and candidate on the same device/build:
- Cold/warm database open and app startup.
- Private note create/read/update/delete, including maximum supported note size.
- Outbox insert, bounded FIFO read, retry update, acknowledgement, quarantine and reconciliation.
- Incremental/full cache sync, cache clear on owner/pairing change.
- Backup/restore and migration throughput.
- p50/p95 latency, peak process memory, database/WAL size, APK/AAB size and native library size.
- Battery/CPU during representative sync load.
- Failure injection for key invalidation, process death, low storage, partial copy, corrupted page, WAL recovery and interrupted atomic switch.
Use representative empty, typical and maximum bounded datasets. Report measured results, device OS/build, ABI, artifact checksums and exact test commands. No performance claim is made before this POC.
## Decision matrix
| Criterion | SQLCipher whole DB | Per-record AEAD | Hybrid |
|---|---|---|---|
| Missed sensitive columns | Lowest risk | High audit burden | Medium/high |
| Schema/metadata confidentiality | Stronger | No | Partial |
| WAL/journal payload coverage | Database encryption boundary | Only encrypted bytes | Depends on field coverage |
| Migration complexity | High; DB conversion | High; every record path | Highest audit complexity |
| Native dependency / ABI | Yes | No additional native DB | Depends |
| License review | Custom Zetetic BSD-style terms | Depends on selected crypto API | Depends |
| Restore/re-enrollment | Requires key envelope design | Requires key envelope design | Requires key envelope design |
| Current disposition | POC candidate | Benchmark comparator | Only if evidence requires it |
## Explicitly not authorized by this evaluation
- No production dependency or Gradle lock change.
- No SQLCipher initialization in production.
- No plaintext-to-encrypted migration.
- No database key creation, export, escrow or rotation.
- No deletion/checkpointing of existing databases or WAL files.
- No change to Bridge authority, outbox semantics, shared-cache ownership or server contracts.
## Remaining owner decision gates
After the POC and license review, the owner must choose the encryption scope, approve the exact Community Edition license/distribution terms (or select a different artifact), approve the recovery factor and decide whether the app may migrate only after a verified restore drill. Production implementation remains a separate high-risk task.

## 2026-12-14 source and toolchain verification addendum

The exact current source inventory was checked against the Android implementation rather than inferred from feature names:

- `PrivateNotesStore` owns `glafira_private_notes.db`, schema v1, with `private_notes(id, title, body, created_at, updated_at)`.
- `OutboxStore` owns `glafira_android_outbox.db`, schema v8. Its tables are `outbox_operations`, `outbox_identity_history`, `outbox_quarantine`, `sync_metadata`, `shared_entity_cache`, `sync_tombstone_cache`, `sync_domain_metadata`, `sync_shared_cache_binding`, `sync_paged_snapshot_metadata`, `sync_paged_snapshot_entities`, and `sync_paged_snapshot_tombstones`.
- The outbox operation row includes owner/device/session IDs, domain and aggregate IDs, operation type/schema version, payload BLOB, payload hash, base/device sequence, timestamps/expiry, correlation/causation IDs, serialized size, fingerprint, attempt count and last-attempt time. These are not merely disposable cache fields.
- The quarantine table is created from the outbox schema and adds a quarantine reason and quarantine timestamp. It must migrate with the primary queue.
- Snapshot entities contain `payload_json`; snapshot tombstones contain aggregate IDs, versions and sync sequence. Snapshot metadata carries snapshot identity, expiry, watermark/retained floor and cursors.
- No third Android SQLite helper was found in the inspected app storage boundary. Adjacent SharedPreferences and Android Keystore records remain separate as described above.

### Exact 4.21.0 artifact facts

The v4.21.0 upstream Android module sets `minSdkVersion 23`, `compileSdkVersion 36`, `targetSdkVersion 36`, and NDK `25.2.9519653`. Its README documents API 23+ and four ABIs: `armeabi-v7a`, `arm64-v8a`, `x86`, and `x86_64`. The Community Maven artifact is `net.zetetic:sqlcipher-android:4.21.0`; the vendor's integration guide explicitly pairs it with `androidx.sqlite:sqlite:2.7.0`.

The published POM declares `org.jetbrains.kotlin:kotlin-stdlib:2.2.10` (compile) and `androidx.sqlite:sqlite:2.7.0` (runtime). The POM also says richer Gradle module metadata is published and should be preferred. This is not a complete dependency lock: exact transitive resolution, metadata and artifact SHA-256 fingerprints must come from the isolated Gradle POC and its reviewed candidate artifact.

The current GLAFIRA app is compile/target SDK 35, min SDK 26, AGP 8.7.3, Gradle 8.9 and Kotlin plugin 2.0.21. The SQLCipher 4.21.0 build's API 36 baseline is therefore a hard compatibility gate. Android's API 36 compatibility guidance requires AGP 8.9.1 or newer; AGP 8.9 requires Gradle 8.11.1 or newer. The current baseline cannot simply consume the AAR without a coordinated POC. Kotlin stdlib 2.2.10 resolution must also be tested against the pinned Kotlin plugin; do not infer binary compatibility from a POM declaration alone.

The upstream release page marks 4.21.0 as a signed stable release and 5.0.0-rc as a pre-release. Zetetic's 2026-12-01 release note says 4.21.0 may be the final SQLCipher 4 release and recommends evaluating SQLCipher 5. This makes a long-term maintenance review part of the POC exit criteria; it does not justify adopting 5.0.0-rc.

### License reconciliation

The vendor describes the Community license as a custom BSD-style license and requires reproduction of the complete license grant and copyright statement in a user-accessible place. It must not be labelled Apache-2.0 or automatically normalized to SPDX BSD-3-Clause.

The source tag's `LICENSE` file says `Copyright (c) 2008-2023, ZETETIC LLC`; the current vendor Community Edition guidance asks redistributors to reproduce `Copyright (c) 2008-2026, ZETETIC, LLC`. This discrepancy must be reconciled against the exact published AAR/version and vendor-supplied license before shipping. The implementation should not silently edit the vendor license or guess which year applies. Record the final notice in the app's Open Source Notices surface and include notices for the exact packaged SQLite/native crypto dependencies.

**Updated conclusion:** 4.21.0 remains the preferred candidate for a non-production compatibility POC, but API 36/toolchain alignment, exact Gradle dependency verification, license reconciliation, ABI/package inspection, migration fault injection and physical Realme 8i benchmarks are still open. No production adoption is approved by this addendum.

Primary source references:
- [Signed SQLCipher Android v4.21.0 release](https://github.com/sqlcipher/sqlcipher-android/releases/tag/v4.21.0)
- [v4.21.0 upstream Android README](https://github.com/sqlcipher/sqlcipher-android/blob/v4.21.0/README.md)
- [v4.21.0 Android Gradle configuration](https://github.com/sqlcipher/sqlcipher-android/blob/v4.21.0/sqlcipher/build.gradle)
- [Published Maven POM and Gradle metadata notice](https://central.sonatype.com/artifact/net.zetetic/sqlcipher-android/4.21.0)
- [Zetetic Community Edition license requirements](https://www.zetetic.net/sqlcipher/license/)
- [SQLCipher 4.21.0 / 5.0.0-rc release note](https://www.zetetic.net/blog/2026/12/01/sqlcipher-4.21.0-and-5.0.0-rc-release/)
- [Android Gradle Plugin compatibility table](https://developer.android.com/build/releases/gradle-plugin)

