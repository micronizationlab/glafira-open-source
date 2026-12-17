# GLAFIRA 041 — Session absolute-expiry owner decision packet

**Decision date:** 2026-12-17  
**Owner decision:** ACCEPTED — hard seven-day absolute ceiling; renewal does not extend the absolute lifetime.  
**Scope:** Session lifetime contract and implementation proof plan. No runtime or schema change is authorized here.

## 1. Accepted policy

A session family has an immutable absolute-start timestamp established by its initial successful authentication. Its absolute expiry is seven days after that timestamp.

- Applies to Owner and Device session families.
- Token renewal may rotate the bearer token and update the current session/idle TTL, but must preserve the original family absolute-start timestamp.
- Renewal never moves the seven-day absolute deadline.
- At the absolute deadline, the entire family is expired and cannot be renewed using the old family.
- A new full authentication creates a new session family and a new absolute-start timestamp.
- Wall-clock display timestamps may be recorded, but enforcement must use a clock model consistent with the accepted Mother Core authority and must not allow wall-clock rollback to extend a session.

The existing 12-hour Owner and 15-minute Device session lifetimes remain distinct current TTL values. They are not replaced by the seven-day ceiling. Effective validity is bounded by whichever expires first: the current session TTL or the seven-day family ceiling.

## 2. Renewal and revocation semantics

1. Every renewal is bound to the existing live session family and fresh proof required by its current contract.
2. The successor token inherits the same absolute-start and absolute-expiry values.
3. A revoked session/device or invalidated policy grant cannot be renewed merely because the absolute deadline has not elapsed.
4. A policy revision change continues to follow the merged policy-version contract; absolute expiry does not replace live grant/session checks.
5. Reauthentication after absolute expiry is a new authentication event, not a renewal.

## 3. Required proof gates

- Owner session renewal preserves the original family start and absolute deadline.
- Device session renewal preserves the original family start and absolute deadline.
- Repeated renewals cannot extend the deadline.
- Expired families cannot be renewed, including after process restart.
- Wall-clock rollback cannot extend the deadline.
- Revoked sessions and devices remain non-renewable.
- Exact replay is idempotent and does not create a second active family.
- Tests cover boundary conditions immediately before, at and after absolute expiry.

## 4. Implementation plan — not authorization to implement

1. Inspect the existing session schema and renewal paths.
2. Define a versioned session-family absolute-start/expiry representation for Core Lite only.
3. Preserve the family timestamps across token rotation.
4. Enforce absolute expiry at admission and at the protected operation boundary.
5. Add deterministic clock and restart tests.
6. Reconcile the local harness evidence with the future Mother Core production authority/clock decision without selecting a production database or fencing design.

**Gate:** do not implement production clock, persistence or multi-instance guarantees as part of the Core Lite task. SQLite remains a candidate for 041's Core Lite harness only.

## 5. Supersession and non-claims

This packet supersedes the prior statement that the seven-day absolute lifetime remained an unaccepted candidate. OQ-041-008 remains open for implementation and proof. The seven-day ceiling is an Owner policy decision; it is not evidence that the runtime currently enforces it.
