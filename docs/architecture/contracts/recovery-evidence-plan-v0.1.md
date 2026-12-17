# Recovery evidence plan v0.1

**Status:** documentation-only evidence plan, reconciled with owner decisions and PR #892 implementation evidence as of 2026-12-17. This document does not approve production readiness.

## Fixed boundary and accepted owner decisions

- Mother Core remains the sole authority for owner identity and recovery state.
- Core Lite remains a dev/test harness only; clients and caches cannot restore authority.
- The recovery key remains valid until explicitly replaced. Initial setup returns it once; Mother Core persists only its Argon2id verifier.
- Recovery requires the recovery key and a minimum 24 continuous hours.
- Elapsed time is measured only with Mother Core `time.monotonic_ns()`. After process restart, the next recovery operation re-anchors the pending attempt and requires a fresh full 24 hours. Wall-clock time never satisfies or shortens the delay.
- If active trusted devices exist, recovery additionally requires Ed25519 proof-of-possession from a currently trusted device, bound to the exact recovery attempt and challenge. If no active trusted devices exist, recovery key plus elapsed delay is sufficient.
- Without the recovery key, recovery is impossible. Email and support are not proof.
- PR #892 implements recovery-key initialization, verifier-only storage, explicit rotation, the monotonic delay/restart rule, conditional trusted-device PoP and revocation of prior sessions.
- Owner-selected notification obligation remains: notify active devices. Delivery mechanism and evidence of obligation/delivery remain open.
- No production persistence/database or authority topology is selected by this evidence plan.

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
- The 24-hour minimum is an accepted owner policy, not a candidate.
- The monotonic clock is the accepted elapsed-time source. Wall-clock rollback/forward changes do not advance the delay.
- A Mother Core process restart resets the pending attempt to a fresh full 24-hour interval; this is deliberately conservative.
- Concurrent starts and their exact durable transaction/authority guarantees remain subject to the existing Mother Core implementation and further failure-injection evidence.

### Recovery completion

Evidence should establish:
- the same recovery lifecycle reached its authoritative completion state;
- the required proof and delay conditions were satisfied;
- prior access was revoked where required;
- verifier replacement was completed or explicitly left pending under an owner-approved state;
- the resulting owner/device/session state and audit evidence are consistent;
- notification obligation status is recorded separately from delivery status.

Completion must not resurrect revoked devices, sessions, permissions or old credentials.

## Remaining evidence questions

1. Which audit event classes and fields prove recovery start, pending restrictions, proof checks, completion and session revocation without exposing secrets?
2. What retention duration, access-control policy and export restrictions apply to recovery/security audit metadata? Durations and storage policy remain separately governed.
3. How is the owner-selected notification obligation durably created for every active device, and how are delivery, retry, unavailable-device and delivery-failure states recorded separately?
4. What failure-injection evidence proves that recovery cannot race with login, session renewal, enrollment, permission changes or a second recovery attempt?
5. What operational evidence demonstrates rate limits, lockout/availability trade-offs, proof-factor independence and resistance to recovery abuse?
6. What is the precise operational handling if the recovery key is compromised, lost or intentionally rotated while a recovery is pending? Rotation invalidates pending recovery; the offline custody procedure remains outside this implementation.
7. Which authority/persistence guarantees are needed for multi-instance fencing and durable audit/notification obligations? This remains a separate owner decision; no database or authority mechanism is selected here.

No-device recovery proof and elapsed-time clock policy are no longer open: the owner decisions above resolve them.

## Required race and negative test cases

| Test | Expected contract result / evidence |
|---|---|
| Positive recovery | One authoritative recovery lifecycle completes only after required evidence; audit links start and completion. |
| Replay recovery proof | Replayed evidence is rejected; no second completion or trust restoration. |
| Wall-clock rollback/forward jump | It has no effect on the monotonic 24-hour interval. | 
| Mother Core process restart | Pending recovery is re-anchored and requires a new full 24-hour interval. |
| Audit unavailable | Protected recovery transition fails closed; no false completion receipt. |
| Notification failure | Obligation and delivery failure remain distinct; operation/recovery state is not misreported. |
| Concurrent recovery starts | Outcomes are serialized by an as-yet-unselected safe mechanism; ambiguity remains blocked, not silently accepted. |
| Dangerous operation during recovery | Denied while recovery restriction is active. |
| Recovery completion vs login race | No login succeeds against stale pre-recovery authority; reconcile against Mother Core. |
| Recovery completion vs renewal race | Renewal cannot preserve access invalidated by recovery. |
| Recovery completion vs enrollment race | Enrollment must be evaluated against the completed recovery state; no stale proof or device resurrection. |

## Failure evidence

At minimum preserve the GLAFIRA 041 distinctions for MISSING_EVIDENCE, OWNER_RECOVERY_PENDING, OWNER_COMPROMISED, REPLAY_DETECTED, AUDIT_UNAVAILABLE, RECOVERY_DEADLINE_NOT_MET, AUTHORITY_EPOCH_UNKNOWN, CONCURRENCY_CONFLICT and NOTIFICATION_OBLIGATION_FAILED. The approved monotonic clock plus restart-reset rule replaces the earlier UNKNOWN clock-source question. Do not invent retry rules beyond the identity contract.

## Change boundary

This plan records the already implemented recovery-key/Argon2id verifier, Ed25519 PoP and monotonic_ns restart-reset policy from PR #892; it does not select additional token, storage, lock, notification-delivery, database, persistence, authority, cryptographic or key-custody mechanisms. No ADR or BLOCK_REGISTRY status changes; no code, dependencies, lockfiles, CI or workflows are changed.

## Rollback

Remove this single documentation file.