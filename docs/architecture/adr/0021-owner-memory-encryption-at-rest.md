# ADR-0021 — Stage 1 Owner-Memory Encryption at Rest and Recovery

- **Status:** Proposed — owner decision required; not accepted for implementation
- **Date:** 2026-12-13
- **Decision owner:** Repository owner
- **Related workstreams/issues:** #485 persistent owner memory, #487 security design, #275 encrypted Core Lite backup/restore, ADR-0010–ADR-0016

## Context and verified current state

Stage 1 assigns shared owner memory to the Windows Core Lite SQLite database. The memory repository is not yet implemented (#485). This ADR therefore defines a security boundary before memory records or encryption schema are added; it does not claim that live SQLite data is encrypted.

Evidence reviewed in the current source:

- Mother Desktop resolves the Core data directory to `%LOCALAPPDATA%\GLAFIRA\Mother` (with a per-user fallback). Core Lite opens `mother-core.sqlite3` as ordinary SQLite. No SQLCipher or other database encryption layer is configured. `Database.initialize()` explicitly executes `PRAGMA journal_mode = WAL` and fails closed unless SQLite confirms WAL mode; WAL is therefore part of the current storage baseline, not an unverified assumption.
- The app does not explicitly create or verify a custom Windows DACL for the data directory. The current protection relies on the inherited per-user `LOCALAPPDATA` ACL. The application must not describe that as a separately enforced or audited ACL until a Windows test verifies the actual directory and file ACLs.
- `BackupRecoveryKeyStore` stores the backup archive recovery key under `security/backup-recovery-key.dpapi`. It uses Windows DPAPI `CurrentUser`, application-specific entropy, reparse-point checks and atomic temporary-file replacement. The store's own error states that it cannot be opened by another Windows user profile.
- The backup archive format is separate: `encrypted_backup.py` uses AES-256-GCM, a 32-byte random owner-held recovery key, a 12-byte nonce, a 16-byte authentication tag, canonical authenticated header metadata, chunked I/O and a SHA-256 plaintext integrity check. Backup-key rotation re-encrypts archives; it does not encrypt live SQLite rows.
- Backup startup is disabled when the DPAPI-protected archive recovery key is not configured. This key store currently protects backup archive key material only; it is not a memory DEK manager.
- DPAPI CurrentUser protection is not a portable recovery mechanism for a replacement Windows device or a different Windows profile. No portability assumption is permitted.

## Proposed decision — not yet accepted

**Preferred option for evaluation:** encrypt only owner-memory payloads at the record boundary with the already approved `cryptography==46.0.3` AES-GCM implementation, rather than encrypting the entire Core Lite SQLite database. Keep the proposal separate from the existing backup archive key and do not reuse that key until the owner explicitly chooses the recovery relationship.

This is a recommendation for a proof-of-concept, not an implementation authorization. The owner must decide the recovery factor and whether per-record encryption is the accepted Stage 1 design.

### Proposed key hierarchy

1. Generate an independent random 256-bit owner-memory data-encryption key (`K_mem`) only after the owner explicitly enables persistent memory and completes the selected recovery setup.
2. Protect the local `K_mem` copy with Windows DPAPI `CurrentUser`, using application-specific entropy bound to the owner identity, key identifier and format version. Store it outside backup archives under a dedicated security path. Use atomic write/replace, bounded format parsing and reparse-point rejection consistent with the existing key-store pattern.
3. Create a portable recovery envelope for `K_mem` under a dedicated owner-held recovery code or an owner-authorized trusted-device recovery flow. Do not store the recovery code or plaintext `K_mem` in SQLite, logs, QR payloads, environment variables or GitHub.
4. Keep the backup archive recovery key independent. The existing AES-GCM backup archive continues to protect the database snapshot as a whole. The portable memory-key envelope must be included in the encrypted snapshot so it can be recovered after a restore; a DPAPI blob alone is insufficient on a replacement device.
5. A restored/reinstalled Windows profile must unwrap the portable envelope only after owner recovery authorization, then create a new local DPAPI wrapper. A trusted device may authorize a one-time recovery grant, but must not transmit raw keys through QR or ordinary Bridge payloads. The exact public-key key-wrapping protocol must be separately specified; Ed25519 signatures are not an encryption scheme.

### Proposed record envelope

| Field | Proposed purpose |
|---|---|
| `format_version` | Reject unknown or downgraded ciphertext formats |
| `key_id` | Select the active or retained memory key during rotation |
| `nonce` | Fresh 96-bit AES-GCM nonce for each record version; enforce no reuse under a key |
| `ciphertext` | Encrypted owner-confirmed memory content, including the GCM authentication tag |
| `aad_version` | Bind the authenticated-data layout to the schema version |

Authenticated associated data should bind stable, non-secret context: owner scope identifier, memory entry identifier, record version, key identifier and format version. Do not include mutable display metadata unless its update is performed as part of the same authenticated record version.

Encrypt/decrypt only the memory payload. Keep only the minimum metadata needed for bounded indexing in cleartext; any sensitive title, tags or provenance fields must be encrypted or explicitly approved as non-sensitive metadata. Do not add plaintext FTS indexes over encrypted content.

### Atomicity, integrity and rotation

- Encrypt before writing; insert/update ciphertext, nonce, key ID and version in one SQLite transaction. A failed transaction must leave the prior committed version intact.
- On decryption, authenticate before returning plaintext. A tag failure, unknown key ID, malformed envelope or unsupported version fails closed with a stable non-secret error. Never regenerate a missing/corrupt key or overwrite ciphertext automatically.
- Key creation and local DPAPI-wrapper replacement use a same-directory temporary file, flush/fsync and atomic replace; reject symlinks/reparse points and validate size/version before unprotecting.
- Rotation uses an explicit pending key state. Re-encrypt records in bounded transactions, verify every resulting envelope and a restore-capable backup, then commit the new current key. Retain the old key until the owner-approved rollback/backup-retention condition is satisfied. Interrupted rotation must resume or roll back deterministically; never discard the only decrypting key.
- Record deletion is not equivalent to physical secure erase. SQLite WAL, free pages, filesystem snapshots and backups may retain ciphertext. Permanent purge requires explicit owner consent and a defined backup-retention policy. Do not promise SSD-level physical erasure. If cryptographic erasure is later required, per-entry key wrapping and deletion of every retained wrapper need a separate design and test.

## Component and license evidence

- **AES-GCM implementation:** [pyca/cryptography](https://github.com/pyca/cryptography), exact Core Lite pin `cryptography==46.0.3`, Apache-2.0 OR BSD-3-Clause, already present in the hash-pinned Python lock. The proposed record encryption adds no package or transitive dependency.
- **Local key protection:** Windows Data Protection API (`CryptProtectData` / `CryptUnprotectData`), `CurrentUser` scope, Windows platform API; no separate NuGet, Python or Rust package is proposed. DPAPI does not provide cross-profile or replacement-device portability by itself.
- **Persistence:** Python standard-library `sqlite3` with SQLite (public domain); no SQLCipher or other encrypted-database artifact is selected.
- **Backup:** existing Core Lite AES-256-GCM archive implementation; archive key custody remains separate from the proposed memory DEK.
- **Recovery KDF:** no KDF is required for a uniformly random 256-bit recovery code. If the owner instead chooses a human-entered passphrase, the existing Argon2id implementation/version must be separately reviewed for exact parameters and benchmarked; this ADR does not authorize changing password-hashing parameters.
- **Alternative database encryption:** SQLCipher Android/Windows artifact, version, native ABI, direct/transitive licenses and commercial/community terms are not selected or approved by this proposal.
- **Platform support:** per-record DPAPI wrapper is Windows Core Lite only. Android does not host the Stage 1 shared memory database and is outside this ADR's local key-store implementation scope.

No new direct or transitive dependency is authorized. A future implementation PR must retain the exact existing Python lock and provide a license/provenance diff proving that the dependency graph did not change.

## Alternatives considered

| Option | Advantages | Disadvantages / risks | Current disposition |
|---|---|---|---|
| DPAPI-protected per-record AES-GCM | Uses existing Windows DPAPI and approved `cryptography`; encrypts only owner memory; preserves ordinary SQLite for other Core domains; can support portable recovery with a separate envelope | Requires key manager, recovery envelope, rotation and backup integration; DPAPI wrapper alone is not portable | **Preferred for proof-of-concept; owner decision pending** |
| Encrypted SQLite database/container (for example SQLCipher) | Broad at-rest coverage for the database and WAL; established database-level model | Encrypts unrelated tasks/identity/metadata as well as memory; introduces native dependency, ABI/packaging/license review, migration and backup changes; performance and restore impact unmeasured | Not selected; requires separate artifact/license/performance evidence |
| Windows per-user ACL only (defer encryption) | No new dependency or cryptographic migration; minimal runtime cost | Protects only against other local accounts under the inherited ACL; does not protect against same-user malware, profile compromise or copied database/backup; no explicit DACL is set by current app code | Temporary deferral only if owner explicitly accepts the residual risk |

## Recovery and backup behavior

- **Same Windows profile, app reinstall:** DPAPI may continue to work if the original Windows user profile and DPAPI master-key material remain intact. This must be tested; it must not be assumed after profile deletion/reset.
- **Different Windows profile or replacement device:** the local DPAPI wrapper is not sufficient. Restore requires the encrypted backup archive recovery key plus the owner-approved memory recovery code or trusted-device authorization for the portable memory envelope. After successful recovery, create a new local DPAPI wrapper.
- **Missing recovery material:** memory remains unavailable and the system fails closed. Never fall back to plaintext, silently generate a new key, or delete encrypted records.
- **Backup archive:** continue to use the existing archive AES-GCM format. The memory portable-key envelope is ciphertext inside the SQLite snapshot and therefore inside the encrypted archive. Do not place raw DEKs or recovery codes in backup manifests.
- **Key rotation:** archive recovery-key rotation and memory DEK rotation are separate operations unless the owner explicitly chooses to couple them. A coupled design must prove that both rotations are crash-safe and restore-compatible.

## Performance, resource and platform consequences

Per-record AES-GCM work is linear in the memory payload size and uses the already installed cryptography package; no additional model, GPU, service, database engine or background worker is needed. When no owner-memory records exist, there is no record encryption/decryption work. Exact latency and memory overhead have not been measured and must not be invented.

Before acceptance, benchmark create/read/update/list and backup/restore with representative 1 KiB, 32 KiB and maximum-size memory entries on the Stage 1 Windows target. Measure p50/p95 latency, peak memory, SQLite transaction duration and WAL growth. Test with an empty memory store to confirm no recurring cost. SQLCipher, if reconsidered, needs a separate full-database benchmark and native packaging audit.

## Implementation acceptance criteria if the owner accepts this proposal

1. Owner consent is required to enable memory and initialize recovery material; memory writes remain disabled until recovery setup is complete.
2. No plaintext owner-memory payload is written to SQLite, WAL, temporary files, logs, diagnostics, crash reports or backup manifests.
3. AES-GCM envelopes are versioned, bounded, authenticated and protected against nonce reuse.
4. Local key storage uses DPAPI CurrentUser and the existing atomic/reparse-point safety pattern; no raw key is persisted.
5. Replacement-device recovery succeeds with the approved recovery factor and produces a new DPAPI wrapper; wrong profile, wrong code, missing key and corrupt envelope fail closed.
6. Backup/restore preserves encrypted memory and the portable recovery envelope without exposing raw key material.
7. Rotation is crash-safe, bounded, verified and reversible until the owner-approved commit point.
8. Tests cover tampering, truncation, wrong AAD, nonce collision prevention, unknown version, interrupted writes, interrupted rotation, missing DPAPI material, backup restore on a clean profile and replacement-device recovery.
9. Permanent purge semantics explicitly distinguish live database deletion, WAL/checkpoint behavior and backup retention.
10. Benchmarks use the actual Stage 1 Windows target; no encryption overhead is claimed before measurements.

## Unresolved owner decisions

1. **Encryption scope:** accept per-record AES-GCM as the preferred direction, choose whole-database encryption, or explicitly defer to ACL-only for the first memory release?
2. **Recovery factor:** use a dedicated 256-bit memory recovery code, derive a wrapping key from an existing owner recovery code, reuse the backup recovery key, or require trusted-device authorization? Reuse/coupling must not be assumed.
3. **Availability gate:** should persistent memory remain unavailable until a portable recovery factor has been verified by a restore drill?
4. **Trusted-device recovery:** what minimum device quorum/owner approval is required, and which separately reviewed key-wrapping protocol should be used?
5. **Retention and purge:** how long may encrypted memory remain in backup generations, and what owner confirmation is required for permanent purge?
6. **ACL baseline:** is inherited `LOCALAPPDATA` protection sufficient for Stage 1, or must the installer/app set and verify an explicit per-user DACL before memory is enabled?

## Approval

- **Owner decision:** Pending. This ADR is a proposal only.
- **Implementation authorization:** Not granted by this proposal.
- **Dependencies or schema changes:** None authorized.
