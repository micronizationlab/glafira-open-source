# GLF-BLK-047 — restic and archive key custody decision memo

- Status: **decision memo only; no key-layering option selected**.
- Governing issue: #898.
- Task contract: `.autonomy/tasks/active/glf-047-key-layering-memo-001.json`.
- Scope: compare existing key layers and owner requirements before implementation.

## 1. Key inventory — four distinct security objects

| Security object | Current / intended role | What it is not |
|---|---|---|
| GLAFIRA Owner recovery key | Identity recovery in Mother Core; created during owner setup, returned once, only Argon2id verifier persisted; PR #892 | Not a backup/archive key and not a restic repository password |
| AES-256-GCM archive recovery key | 256-bit key used by `encrypted_backup.py` to authenticate/decrypt a versioned encrypted archive; generated for the caller and not persisted by that module | Not the GLAFIRA Owner identity recovery key |
| DPAPI operational copy | `backup_key_store.py` stores current and pending archive recovery keys in a Windows CurrentUser DPAPI-protected blob under `data_dir/security`, separate from the backup directory | Not owner-held offline escrow; it is bound to the Windows user profile and host recovery context |
| restic repository password/key | Required to access an encrypted restic repository; official restic documentation permits multiple keys in one repository | Not the archive key or the GLAFIRA Owner recovery key |

No actual key values, sample secrets, passwords or escrow contents belong in this document or the repository.

## 2. Owner requirements that are already fixed

- Backup engine family: restic.
- Destination topology: separate local disk plus offsite media; cloud destinations excluded.
- Key custody requirement: owner-held key plus offline escrow.
- A backup must remain recoverable after loss of the primary host and its local user profile.
- The GLAFIRA Owner identity recovery key remains a separate identity credential.
- No secret-management vendor, host secret store, credential-delivery mechanism, key count or rotation schedule has been selected.

## 3. Restic repository facts relevant to custody

The official restic repository-preparation documentation states:
- a repository requires a password/key for access;
- losing the password makes the repository data irrecoverable;
- one repository can contain multiple keys;
- automated password supply can use an environment variable, a password file or a password command.

These are product capabilities, not GLAFIRA decisions. This memo does not choose any of those credential-delivery methods.

Official documentation:  
https://github.com/restic/restic/blob/master/doc/030_preparing_a_new_repo.rst

## 4. Encryption-layering alternatives

### Option A — keep AES-256-GCM archives as opaque payloads inside an encrypted restic repository

Flow:

`consistent SQLite snapshot → existing AES-256-GCM archive → encrypted restic repository → local disk + offsite media`

**Advantages**
- Preserves the existing authenticated archive format and its standalone restore/key-rotation path.
- Restic handles repository snapshots, deduplication, retention and repository integrity around already encrypted archive files.
- A restic repository copy does not expose the plaintext database snapshot even if archive-level encryption is later mishandled.

**Costs and risks**
- Two independent secrets are required for full recovery: archive recovery key and restic repository password.
- Both secrets need owner-held offline escrow and separate restore verification.
- Losing either key makes that layer unrecoverable; having only the DPAPI copy fails after loss of its Windows profile/host.
- Double encryption adds CPU/I/O overhead and more failure points; actual impact must be measured.
- Key rotation and incident response must define which layer is rotated and how all retained snapshots remain readable.

**Not selected.**

### Option B — use restic repository encryption for new restic-backed snapshots; retain AES-256-GCM for legacy/standalone archives

Flow for new restic backups:

`consistent SQLite snapshot + versioned manifest → encrypted restic repository → local disk + offsite media`

Legacy/standalone archives continue to use their existing AES-256-GCM recovery key and restore path.

**Advantages**
- New restic-backed recovery has one repository-password layer rather than an archive key plus repository password.
- Avoids wrapping an already encrypted archive in a second encryption layer for the new path.
- Retains backward compatibility for existing encrypted archives.

**Costs and risks**
- New restic snapshots would no longer use the current AES-256-GCM archive envelope; the consistent-snapshot boundary, manifest authentication, integrity validation and isolated publication safeguards must be re-established for the direct restic path.
- Two recovery formats would coexist during transition.
- Existing archive keys and DPAPI state still need long-term escrow for historical backups.
- The exact restic source include/exclude policy and repository metadata must be specified to prevent secrets or transient identity material from entering snapshots.

**Not selected.**

### Option C — reuse one secret across identity recovery, archive encryption and restic repository access

**Rejected.** It would couple identity compromise, backup compromise and repository compromise into one common-mode failure, and it violates the required separation between Owner identity recovery and backup custody.

### Option D — treat the Windows DPAPI blob as the only escrow

**Rejected.** DPAPI CurrentUser protection is tied to the Windows user profile and is not an independent offline recovery copy for loss of the host/profile.

## 5. Custody and recovery matrix

| Event | Option A consequence | Option B consequence | Required control |
|---|---|---|---|
| Primary host lost | Need restic password and archive key | Need restic password for new backups; legacy archive key for old archives | Offline escrow independent of host and repository |
| Windows user profile lost | DPAPI copy unavailable; owner escrow must restore archive key | DPAPI copy unavailable for legacy archives; restic key remains separately escrowed | Never rely solely on DPAPI |
| Restic password lost | Repository inaccessible even if archive key survives | New restic repository inaccessible | Owner-held offline escrow and tested recovery |
| Archive key lost | Restic data may be intact but archive payload cannot be decrypted | Legacy AES-GCM archives inaccessible; new restic snapshots may remain restorable | Preserve legacy key escrow for retention lifetime |
| Restic password compromised | Repository confidentiality at risk | Same | Defined repository-key rotation and incident response |
| Archive key compromised | All archives using that key are at risk | Legacy archives using that key are at risk | Archive re-encryption/rotation procedure and retained-snapshot handling |
| Owner identity recovery key compromised | Must not grant backup access | Must not grant backup access | Strict credential separation |
| Local/offsite media diverge | Both layers and each copy must be verified | Each repository/copy must be verified | Independent integrity and restore drills |

## 6. Exact owner decisions still required before implementation

1. Does “owner-held key + offline escrow” apply to the restic repository password only, the AES-256-GCM archive recovery key as well, or both?
2. Is the intended design Option A (nested encryption) or Option B (restic-only encryption for new restic snapshots while preserving legacy archives)?
3. Will local and offsite media be copies of one repository or separate repositories? If separate, are their repository passwords shared or distinct?
4. Which operational credential-delivery method is acceptable after the owner has selected the key custody design: protected environment, password file, password command or another mechanism?
5. What is the offline escrow medium, custody/access policy, redundancy and periodic recovery-test procedure?
6. What key rotation and compromise-response procedure applies to each key layer, and how long must old keys remain available for retained snapshots?
7. May the Windows CurrentUser DPAPI store remain only as a host-local operational cache for existing archive keys, or is another approved operational store required?
8. What is the required restore sequence and evidence for host loss, DPAPI profile loss, restic key recovery and (if Option A) archive decryption?

These questions are intentionally left open. No default is inferred from the current code or restic's command-line capabilities.

## 7. Implementation gates after owner decision

Only after the owner resolves the questions above may a separate implementation task:
- define the exact source snapshot and manifest contract;
- define which files/archives enter the restic repository;
- define where each secret is created, held, delivered, rotated and escrowed;
- prove restore from local disk and offsite media after loss of the host/profile;
- verify all old retained archives remain readable;
- prove no identity recovery secret, session token, device private key or transient challenge is backed up as a usable credential;
- measure backup/restore CPU, I/O, storage and RPO/RTO.

Each implementation remains a single independent PR. No stacked PRs or code changes are part of this memo.

## 8. Non-decisions

- No key-layering option is approved.
- No restic password or archive key is created, rotated, copied or stored.
- No environment variable, password file, password command, DPAPI extension or secret manager is selected.
- No binary pin, dependency, runtime code, tests, lockfile, configuration or production repository is changed.
- No database, persistence or authority choice is made.
- Cloud destinations remain excluded; owner-held offline escrow remains mandatory.
