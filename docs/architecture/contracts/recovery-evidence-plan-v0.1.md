# Recovery evidence plan v0.1

**Status:** documentation-only evidence plan. No recovery mechanism or policy value is approved by this document.

## Fixed boundary and candidate values

- Mother Core remains the sole authority for owner identity and recovery state.
- Core Lite remains dev/test harness only; clients and caches cannot restore authority.
- Candidate recovery delay: 24h, pending owner confirmation; mechanism UNKNOWN.
- Candidate minimum recovery delay: 24h, pending owner confirmation; clock safety mechanism UNKNOWN.
- No-device recovery evidence remains an open owner/security question.
- No token format, storage, lock, clock source, notification mechanism or database is selected.

## Evidence lifecycle

### Recovery start

Record enough safe evidence to establish:
- which owner recovery lifecycle was requested;
- that the request passed the currently approved proof/eligibility checks;
- the authoritative start state and time evidence, without assuming a clock mechanism;
- the device/session context and reason class needed for audit;
- that the recovery restriction is active and dangerous/trust-changing operations are blocked;
- that a notification obligation, if required by the governing contract, is separately recorded from delivery.

Do not record recovery keys, private keys, raw proof, credentials, open session tokens or private owner content.

### Recovery pending

- A pending recovery state is authoritative only when recorded by Mother Core.
- Existing access is not silently trusted through the recovery window.
- Old access that may be compromised means revoke affected access according to the approved policy; do not use the delay as a grace period for old credentials.
- A candidate 24h delay is not a hard-coded or approved deadline until the owner confirms it.
- Clock rollback, unsafe time evidence and concurrent starts must fail closed pending a separately approved mechanism.

### Recovery completion

Evidence should establish:
- the same recovery lifecycle reached its authoritative completion state;
- the required proof and delay conditions were satisfied;
- prior access was revoked where required;
- verifier replacement was completed or explicitly left pending under an owner-approved state;
- the resulting owner/device/session state and audit evidence are consistent;
- notification obligation status is recorded separately from delivery status.

Completion must not resurrect revoked devices, sessions, permissions or old credentials.

## Open questions

1. What evidence is sufficient for no-device recovery, and which owner-controlled channel or independent proof is acceptable?
2. Which access classes must be mass-revoked after recovery, and what exceptions, if any, are owner-approved?
3. What evidence proves old access is revoked and cannot be replayed?
4. What constitutes verifier replacement completion, and how is rollback/recovery represented?
5. Which notifications are obligatory, and what evidence proves the obligation was created independently of delivery?
6. What clock-safety evidence is acceptable? Mechanism remains UNKNOWN.
7. How should a second recovery start be treated while a first recovery is pending? No concurrency/locking mechanism is selected.

## Required race and negative test cases

| Test | Expected contract result / evidence |
|---|---|
| Positive recovery | One authoritative recovery lifecycle completes only after required evidence; audit links start and completion. |
| Replay recovery proof | Replayed evidence is rejected; no second completion or trust restoration. |
| Clock rollback | Unsafe time evidence is detected or treated as UNKNOWN; protected completion remains blocked. |
| Audit unavailable | Protected recovery transition fails closed; no false completion receipt. |
| Notification failure | Obligation and delivery failure remain distinct; operation/recovery state is not misreported. |
| Concurrent recovery starts | Outcomes are serialized by an as-yet-unselected safe mechanism; ambiguity remains blocked, not silently accepted. |
| Dangerous operation during recovery | Denied while recovery restriction is active. |
| Recovery completion vs login race | No login succeeds against stale pre-recovery authority; reconcile against Mother Core. |
| Recovery completion vs renewal race | Renewal cannot preserve access invalidated by recovery. |
| Recovery completion vs enrollment race | Enrollment must be evaluated against the completed recovery state; no stale proof or device resurrection. |

## Failure evidence

At minimum preserve the GLAFIRA 041 distinctions for MISSING_EVIDENCE, OWNER_RECOVERY_PENDING, OWNER_COMPROMISED, REPLAY_DETECTED, AUDIT_UNAVAILABLE, RECOVERY_DEADLINE_NOT_MET, CLOCK_SOURCE_UNSAFE, AUTHORITY_EPOCH_UNKNOWN, CONCURRENCY_CONFLICT and NOTIFICATION_OBLIGATION_FAILED. Do not invent retry rules beyond the identity contract.

## Change boundary

This plan selects no token format, storage, lock, clock source, notification mechanism, database, persistence provider, cryptographic profile or key-custody model. No ADR or BLOCK_REGISTRY status changes; no code, dependencies, lockfiles, CI or workflows are changed.

## Rollback

Remove this single documentation file.