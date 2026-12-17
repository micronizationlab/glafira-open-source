# GLAFIRA 041 — clock and deadline implementation inventory

**Inspection date:** 2026-12-17. Evidence only; no production clock authority selected. Updated after notification outbox PR #932 merged.

## Observed implementation classes

| Area | Time mechanism | Persisted or process-local | Current evidence |
|---|---|---|---|
| IdentityStore session/challenge validity | UTC wall-clock strings via identity timestamp helpers | Persisted deadlines and timestamps | Session expiry and absolute expiry are stored; validation compares UTC-normalized timestamps |
| AuditJournal | UTC wall clock; supplied timestamps must include offset and are normalized to UTC | Persisted occurred_at and retention_until | Append rejects naive timestamps; AUTHORITY retention is seven calendar years |
| Database initialization | `time.monotonic()` for bounded startup retry deadline | Process-local | Startup timeout is elapsed-time based, not a persisted wall-clock deadline |
| Recovery cooldown | Monotonic nanosecond clock and process epoch marker | Process-local | Restart starts a new local cooldown epoch; not a cross-process authority |
| Notifications | Event creation/expiry and retry schedule use UTC timestamps | Persisted in Core Lite outbox | Merged PR #932 implements event-time recipient snapshots, UTC expiry/retry timestamps, full-jitter retries and exact Device-bound polling/ACK in Core Lite; production clock authority remains unresolved |

## Distinctions that must remain explicit

1. Wall-clock timestamps identify persisted events and absolute expiry points.
2. Monotonic time measures elapsed durations within a process/runtime clock domain; it must not be persisted as a portable timestamp.
3. A process-local monotonic deadline cannot prove a distributed or restart-stable absolute deadline.
4. UTC normalization prevents timezone representation ambiguity but does not guarantee that the wall clock is correct or synchronized.
5. A seven-day absolute session expiry is a persisted deadline and must not be extended by renewal; it is not a substitute for a selected production time authority.

## Open source-of-truth questions

- Which server-side clock is authoritative for production expiry and event ordering?
- What is the permitted clock-skew behavior at the authenticated server boundary?
- Which transitions must fail closed when wall-clock validity is uncertain?
- How are multi-instance ordering and deadline checks reconciled without selecting a fencing or persistence design here?

## Boundaries

No production clock source, distributed clock, authority epoch, fencing, PostgreSQL or persistence architecture is selected. No runtime change, build, protected-path edit, Android/Windows build, PR #899 merge, 047 or 042 start.
