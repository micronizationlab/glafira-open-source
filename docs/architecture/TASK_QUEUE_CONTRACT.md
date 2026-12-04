# Task Queue Contract

**Status:** normative architecture contract; implementation status is tracked separately in the Implementation Register.

## Purpose

Provide durable task scheduling and recovery without making Mother Local depend on a separately deployed Server, PostgreSQL, Redis or a broker. The Core depends only on the GLAFIRA-owned TaskQueue contract.

## Deployment profile selection

| Profile | Adapter | Durable source of truth | Dispatch |
|---|---|---|---|
| Mother Local | LocalTaskQueue | Local SQLite | In-process asyncio dispatcher |
| Mother LAN | LocalTaskQueue | Same local SQLite on Mother | In-process asyncio dispatcher; LAN clients submit through authenticated Bridge |
| Server | RedisTaskQueue (optional) | PostgreSQL | Redis wakeups/leases/dispatch signals; PostgreSQL remains authoritative |

Profile selection is explicit at Core startup. No implicit fallback from local to remote execution is allowed. Mother Local must start with external networking disabled and PostgreSQL/Redis absent. A local Desktop UI may communicate with its supervised Core sidecar over loopback only (127.0.0.1 / ::1) or an explicitly defined local IPC transport. Loopback is not external network access. The local listener must reject non-loopback interfaces; LAN access is available only through the authenticated Mother LAN Bridge profile.

## Interface responsibilities

The language-neutral interface exposes these operations (names may be adapted to idiomatic APIs without changing semantics):

- enqueue(task, idempotency_key): persist acceptance before acknowledging.
- claim(worker_id, lease_duration): atomically claim eligible work and return a typed result:
  - `Claimed { task_id, lease_token, lease_expires_at, attempt, checkpoint }`;
  - `NoWork { retry_after }`; or
  - `ClaimUnavailable { retryable, error_class }`.
- heartbeat(task_id, lease_token): renew a valid lease.
- checkpoint(task_id, lease_token, checkpoint): persist a resumable checkpoint.
- complete(task_id, lease_token, result_reference): commit terminal success exactly once for the current fenced lease.
- fail(task_id, lease_token, error_class, retry_policy): persist failure and bounded retry schedule.
- cancel(task_id, actor, reason): atomically request cancellation and fence the active lease; final cancellation is recorded only after in-flight effects are reconciled or compensated.
- get(task_id) and list(filter, cursor): query durable task state.

The interface returns typed outcomes, not Redis keys, asyncio objects, SQLAlchemy sessions or vendor-specific exceptions. Every lease-bearing operation validates both the opaque lease token and the current lease generation.

## Required invariants

1. Persist before acknowledge: accepted tasks survive process restart.
2. Enqueue idempotency: repeated submission with the same key returns the existing task or deterministic conflict; this key prevents duplicate task creation, not duplicate execution of external side effects.
3. Lease fencing: stale workers cannot heartbeat, checkpoint, complete or fail after a newer lease is issued or cancellation has fenced their generation.
4. Claim contract: every successful claim returns the task ID, opaque lease token, expiry, attempt number and last committed checkpoint. Empty queues and temporary claim failures are typed outcomes, not ambiguous nulls.
5. Effect idempotency: every external side effect has a stable effect ID/idempotency key scoped to the logical effect. Use the downstream provider's idempotency facility where available. Task enqueue idempotency alone is insufficient.
6. Unknown-outcome reconciliation: if a worker crashes after issuing an external side effect but before recording its result/checkpoint, the effect is marked `OUTCOME_UNKNOWN`. It must be reconciled with the provider or an authoritative effect ledger before retry. Never blindly repeat an uncertain non-idempotent action.
7. Checkpointed recovery: restart resumes from the last committed checkpoint only after each preceding effect is known committed, safely idempotent, compensated or explicitly reconciled. A checkpoint does not by itself prove that an external side effect did not occur.
8. Cancellation fencing: cancellation atomically records `CANCEL_REQUESTED`, increments/fences the lease generation and prevents the worker from publishing a normal completion using the old lease. An already in-flight external call may still finish; its outcome must be reconciled. The task becomes `CANCELLED` only when no effect remains in flight/unknown and required compensation is complete. If an effect succeeded and cannot be reversed, report the actual outcome (or `CANCELLED_WITH_EFFECT` where appropriate), never a false cancellation.
9. Bounded retries: attempts, timeout, backoff and terminal failure are persisted and capped by task class. Retries are permitted only for known-safe/idempotent effects or after unknown outcomes are reconciled.
10. No Redis authority: loss/flush/unavailability of Redis cannot delete accepted task records, checkpoints or results.
11. Profile isolation: Mother Local code does not import, initialize or probe Redis/PostgreSQL adapters.
12. Explicit server authority: tasks requiring server-authoritative trust, entitlement or ledger decisions remain pending/blocked while Server is unavailable; local queueing does not fabricate approval.
13. Observability: state changes carry task ID, attempt, timestamps and safe error class; sensitive prompts/payloads are excluded from ordinary logs.

## Storage guidance

The local implementation stores task envelope, state, idempotency key, attempts, lease metadata/generation, cancellation state, effect journal, checkpoints, timestamps and safe error metadata in SQLite transactions. Large payloads/results are stored separately by existing data/backup contracts and referenced by opaque IDs. WAL and backup behavior must be covered by restore tests.

The effect journal records at least: task ID, stable effect ID, idempotency key, effect type, start time, outcome state (`PREPARED`, `IN_FLIGHT`, `COMMITTED`, `OUTCOME_UNKNOWN`, `COMPENSATED`), provider reference and reconciliation evidence. A crash between external success and local checkpoint commit must leave enough information to reconcile without blindly repeating the action.

For Server Profile, PostgreSQL stores the same durable task envelope/state/checkpoints/effect journal. Redis may accelerate dispatch and transient coordination. A reconciler must rebuild dispatch signals from PostgreSQL after Redis loss.

## Verification gates

- Start Mother Local with no external network, PostgreSQL or Redis available; verify its Desktop UI can still reach the Core over loopback/IPC while non-loopback listeners are absent.
- Enqueue a task, terminate Core, restart, and verify pending work is recovered without duplicate logical effects.
- Submit the same idempotency key concurrently and verify one logical task.
- Claim work and verify the returned typed result contains a usable lease token and expiry.
- Expire a lease and prove the stale worker cannot checkpoint or complete.
- Crash after an external effect succeeds but before checkpoint commit; verify the effect journal enters `OUTCOME_UNKNOWN` and reconciliation prevents a duplicate side effect.
- Cancel during an in-flight effect; verify lease fencing, outcome reconciliation and truthful terminal state.
- Simulate Redis loss/flush in Server Profile and prove PostgreSQL task state is intact and dispatch is rebuilt.
- Verify server-only task classes remain pending/blocked during Server outage.
- Verify dependency graphs for Android and Mother Local contain no PostgreSQL/Redis/arq packages.

No implementation claim is made until these tests run against actual adapters.
