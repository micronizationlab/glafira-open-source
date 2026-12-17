# GLF-BLK candidate: Clock and deadline semantics

**Status:** Candidate / evidence intake only. Not accepted as an architecture decision or implementation authorization.  
**Workstream:** GLAFIRA 041 cross-cutting Core contracts  
**Authority boundary:** Mother Core remains the sole authority. Core Lite is a dev/test harness only.

## Why this candidate surfaced now

Several independently approved 041 policies now depend on deadlines:

- Owner and Device session families have a hard seven-day absolute expiry.
- Notifications have a fixed seven-day expiry and persisted exponential retry deadlines.
- Audit events have class-specific retention deadlines (including seven calendar years for AUTHORITY).
- Planned Device key rotation has a 24-hour transition window.

These features currently touch different code paths and clock calls. Without one explicit contract, a wall-clock correction, timezone mistake, malformed timestamp or process restart can produce inconsistent expiry and retry behavior.

## Candidate responsibility

Define a small internal clock/deadline contract that separates:

1. **UTC instant:** a persisted point on the timeline, normalized with an explicit UTC offset and documented precision.
2. **Monotonic elapsed time:** an in-process duration measurement for timeouts and waiting; it is not a calendar timestamp.
3. **Persisted deadline:** a UTC instant that must remain interpretable after process restart.
4. **Calendar retention:** a policy-defined calendar duration (for example, seven years) rather than an accidental fixed number of seconds.

The candidate should allow deterministic clock injection in Core Lite tests without granting the test harness authority over production time.

## Required invariants to evaluate

- Never serialize local wall-clock time without an explicit offset.
- Never persist a monotonic counter as a cross-process or cross-restart deadline.
- Never extend an immutable absolute expiry merely because a session token is renewed.
- Retry deadlines must not move the source event's fixed expiry.
- Audit retention calculations must define calendar-year/leap-day behavior.
- Invalid or missing persisted timestamps must fail closed at security-sensitive admission checks.
- A process restart must not silently reset elapsed security windows.
- Clock rollback and forward jumps must have explicitly specified behavior before production implementation.

## Evidence and tests required before acceptance

- UTC normalization and round-trip precision across Kotlin and Python.
- Clock rollback and forward-jump simulations.
- Skewed client clock versus Mother Core clock.
- Restart between deadline creation and expiry.
- Leap-day and calendar-year retention boundaries.
- Retry jitter bounded by the selected backoff policy without extending fixed expiry.
- Session renewal preserving the original family deadline.
- Device transition expiry at the exact boundary.

## Decisions deliberately left open

This candidate does **not** choose:

- authoritative clock source or whether any external trusted-time service is needed;
- acceptable clock-skew bounds or correction policy;
- behavior when authoritative time is unavailable;
- production persistence, database, authority, fencing or multi-instance coordination;
- any new third-party library or dependency.

ADR-0039's selection of kotlinx-datetime remains limited to Kotlin time representation; it does not settle clock authority or authorize implementation.

## Integration boundary

First use: Core Lite deterministic tests and contract conformance only, after a separate implementation task is approved. Production behavior remains out of scope. This memo does not update ADR status or BLOCK_REGISTRY status.

## Rollback

Remove this single candidate memo and its task record. No runtime state or dependency migration is involved.
