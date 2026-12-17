# GLAFIRA 041 — clock and deadline implementation inventory

**Inspection date:** 2026-12-17. Evidence only; no production clock authority selected. Refreshed after PR #925 (seven-day absolute session-family expiry), #1005 (Owner authentication Audit integration) and the protected-operation follow-up #1009.

## Observed implementation classes

| Area | Time mechanism | Persisted or process-local | Current evidence |
|---|---|---|---|
| IdentityStore session/challenge validity | UTC wall-clock strings via identity timestamp helpers | Persisted deadlines and timestamps | Session expiry and absolute expiry are stored; validation compares UTC-normalized timestamps |
| AuditJournal | UTC wall clock; supplied timestamps must include offset and are normalized to UTC | Persisted occurred_at and retention_until | Append rejects naive timestamps; AUTHORITY retention is seven calendar years |
| Database initialization | `time.monotonic()` for bounded startup retry deadline | Process-local | Startup timeout is elapsed-time based, not a persisted wall-clock deadline |
| Recovery cooldown | Monotonic nanosecond clock and process epoch marker | Process-local | Restart starts a new local cooldown epoch; not a cross-process authority |
| Notifications | Event creation/expiry and retry schedule use UTC timestamps | Persisted in Core Lite outbox | Merged PR #932 implements event-time recipient snapshots, UTC expiry/retry timestamps, full-jitter retries and exact Device-bound polling/ACK in Core Lite; production clock authority remains unresolved |
| Device public-key rotation | Owner-approved 24-hour transition window from accepted initiation to commit/expiry; exact clock authority is not selected | Policy accepted; implementation remains blocked by the operation allowlist, critical-permission classification, commit/authority/persistence boundary and lost-old-key exception path |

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


## Update after PR #925 — absolute session-family deadline

PR #925 merged schema v23 support for persisted absolute session-family deadlines in both Owner and Device sessions. The deadline is derived from the original session-family creation time plus seven days. Owner session extension does not move the absolute deadline; Device token renewal carries the original family deadline forward rather than granting a fresh seven days. The existing shorter Owner and Device TTLs remain separate limits.

The current IdentityStore clock helper is still `datetime.now(timezone.utc)`. Session validity, remaining-time reporting, renewal challenge creation and renewal commit compare persisted UTC-normalized deadlines against that wall-clock value. UTC normalization removes timezone-representation ambiguity; it does not make the wall clock trusted, monotonic across restarts or resistant to rollback.

The merged PR #925 task also requires protected-operation authorization to enforce the absolute Device deadline inside the write transaction. A source inspection of current main after #1005 found that OperationJournal._has_live_device_write_grant still checked the shorter expires_at field but omitted absolute_expires_at. PR #1009 is the isolated Core Lite follow-up for that missed enforcement point. Until #1009 passes required checks and merges, do not claim that every protected-write path enforces the seven-day ceiling.

## Current clock-risk interpretation

- Persisted absolute deadlines are wall-clock UTC instants, not monotonic elapsed-time deadlines.
- A backwards wall-clock adjustment can make a previously expired timestamp compare as future again unless the runtime has an independently approved rollback-resistant time policy.
- A process-local monotonic clock cannot be persisted as a portable cross-restart deadline.
- This inventory does not prescribe a high-water timestamp, trusted time source, skew tolerance, failover clock, database, authority epoch or fencing mechanism.
- The production time-authority and rollback policy remain explicit Owner/architecture decisions. Core Lite evidence is not production assurance.
