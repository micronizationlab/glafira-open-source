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


## 7. Current-source evidence map — 2026-12-17

**Inspected main:** `c843e03f292f15d522c9bebfc1c360e9c897f608`. This appendix adds source evidence without accepting the candidate or selecting a clock authority.

| Domain | Current persisted/observed time behavior | Clock/deadline gap |
|---|---|---|
| Owner and Device sessions | Core Lite session rows persist UTC-normalized creation, shorter expiry and immutable `absolute_expires_at`; the seven-day family ceiling is preserved across renewal | Current identity helper uses UTC wall-clock instants. No rollback-resistant production clock or high-water authority is selected |
| Device token renewal | Renewal samples time after the SQLite writer lock, validates shorter and absolute expiry, and carries forward the original absolute deadline | UTC normalization does not prevent wall-clock rollback or forward jumps |
| Notifications | Outbox persists fixed `expires_at` and `next_attempt_at`; polling expires overdue obligations and retries only while expiry remains in the future | Retry deadlines and fixed expiry depend on persisted UTC instants; restart and clock-adjustment policy remains unselected |
| Audit retention | Audit append normalizes event timestamps to UTC and persists class-specific `retention_until`; AUTHORITY retention uses calendar-year arithmetic | Calendar boundary behavior is implemented in Core Lite but does not establish a trusted production time source |
| Device public-key rotation | Owner policy selects a 24-hour transition from accepted initiation to commit/expiry | No rotation state or expiry enforcement exists in current runtime; production time policy remains a prerequisite |

### 7.1 Required test scenarios

- Wall-clock rollback after a session/notification/rotation deadline has been persisted.
- Forward jump that expires a session or obligation prematurely.
- Process restart between creation and expiry of each persisted deadline.
- Malformed, missing, offset-naive or precision-truncated persisted timestamps.
- Exact-boundary equality for session expiry, notification expiry and the future rotation transition.
- Leap-day and calendar-year retention boundaries.
- Client clock skew versus Mother Core wall clock.
- Retry scheduling after expiry, proving retry never extends the fixed source-event expiry.

### 7.2 Deliberate non-decisions

No trusted-time provider, skew bound, rollback high-water algorithm, fallback clock, monotonic persistence model, database, authority, fencing or multi-instance coordination is selected. A process/boot-scoped monotonic reading cannot be persisted as a portable cross-restart deadline. UTC timestamps are representations of instants, not proof that the wall clock is trustworthy.

The candidate remains evidence/intake only. Core Lite is a dev/test harness. No ADR status, BLOCK_REGISTRY, runtime, schema, dependency, Android/Windows source/build or CI/workflow is changed. 047 and 042 remain paused.
