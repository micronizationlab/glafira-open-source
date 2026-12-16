# Backup / Restore Identity Boundaries v0.1

**Status:** Documentation contract; no backup or restore mechanism selected.

## Authority invariants

- Mother Core remains the sole authority after restore.
- Restore must not create a second authority, silent cloud fallback or dual-write.
- Restored client caches are not authoritative.
- A successful file/database restore is not, by itself, proof that identity or access is safe to resume.

## Identity non-resurrection rules

Restore must not resurrect:

- a revoked Device;
- a revoked, expired or invalidated Session;
- a revoked, suspended or expired Permission;
- an Owner identity known to be compromised.

Revoked identity is terminal for that identity instance unless a new owner-controlled enrollment or identity procedure explicitly establishes a new instance. Restore must not silently reverse revocation.

Old session tokens, verifiers or equivalent access material must not become valid merely because an earlier snapshot is restored. The validity of prior credentials must be re-evaluated against current authoritative revocation and policy state.

## Evidence gates

Before restored authority is allowed to serve protected operations, evidence is required that:

1. the restore operation is authorized;
2. the source and target context are identified;
3. the restore result is complete enough for the declared recovery objective;
4. revoked devices, sessions and permissions remain revoked;
5. compromised-owner handling has not been bypassed;
6. old credentials cannot regain validity solely through snapshot restoration;
7. required audit evidence is available;
8. post-restore validation has been completed.

A restore drill is required before any production-readiness or recovery-time claim. A successful copy operation alone is not a restore drill.

## Candidate timing values

- Candidate recovery delay: 24h, pending owner confirmation.
- Candidate absolute session expiry ceiling: 7 days from initial authentication, pending owner confirmation.
- These are candidate values only; this document does not establish deadlines or clock semantics.
- Clock safety mechanism remains UNKNOWN.

## Unknowns deliberately retained

- Backup key custody mechanism: UNKNOWN.
- Restore evidence format and verifier: UNKNOWN.
- Backup tool and storage: not selected.
- Encryption and cryptographic mechanism: not selected.
- Locking, database, clock source and coordination mechanism: not selected.

## Failure and fallback boundaries

- No cloud fallback is enabled by restore failure.
- No client cache may take over Mother Core authority.
- No dual-write or parallel authority is introduced during restore.
- If required identity/revocation evidence is unavailable, protected operations remain denied pending owner-controlled resolution.

## Non-goals

This document does not select backup tooling, storage, encryption, locking, database, token, clock or key-custody mechanisms. It does not change ADR or BLOCK_REGISTRY status.
