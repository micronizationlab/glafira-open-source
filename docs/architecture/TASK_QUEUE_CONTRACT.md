# Task Queue Contract

**Status:** normative architecture contract; implementation status is tracked separately in the Implementation Register.

## Purpose

Provide durable server-authoritative task scheduling, execution, cancellation and recovery for the Stage 1 server-hosted Mother Core. The Core depends only on the GLAFIRA-owned TaskQueue contract. Client-local queues, if present, hold pending submissions only and are not task authorities.

## Deployment profile selection

| Profile | Adapter | Durable source of truth | Dispatch |
|---|---|---|---|
| Stage 1 Server Mother | ServerTaskQueue | PostgreSQL | Server-side dispatcher; Redis may provide transient wakeups/leases/coordination only |
| Android / Server Desktop clients | No authoritative task queue | Server-owned task state; bounded client outbox only for contract-approved submissions | Submit/query through authenticated API/Bridge |

Stage 1 uses the server profile. PostgreSQL is authoritative for accepted tasks, attempts, checkpoints and effect journals. Redis is transient and must never be the only record of accepted work. Clients cannot run a local task queue as a fallback authority. The server deployment/process supervisor is defined separately; Server Desktop does not start or supervise Mother Core. Any future standalone local-node queue profile requires a new owner-approved topology decision and is not a Stage 1 implementation target.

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
9. Bounded retries: the queue selects a retry policy by task type, with an explicit default policy when no override is configured. Each policy defines the maximum attempt count and capped exponential backoff. Attempts, timeout, backoff and terminal failure are persisted and capped by task class. Retries are permitted only for known-safe/idempotent effects or after unknown outcomes are reconciled.
10. No Redis authority: loss/flush/unavailability of Redis cannot delete accepted task records, checkpoints or results.
11. Client/server isolation: Android and Server Desktop do not embed or initialize the server task queue, PostgreSQL/Redis adapters or authoritative task scheduler.
12. Explicit server authority: tasks requiring server-authoritative trust, entitlement or ledger decisions remain pending/blocked while Server is unavailable; local queueing does not fabricate approval.
13. Observability: state changes carry task ID, attempt, timestamps and safe error class; sensitive prompts/payloads are excluded from ordinary logs.

## Storage guidance

The server implementation stores task envelope, state, idempotency key, attempts, lease metadata/generation, cancellation state, effect journal, checkpoints, timestamps and safe error metadata in PostgreSQL transactions. Large payloads/results are stored separately by existing data/backup contracts and referenced by opaque IDs. Backup/restore behavior must be covered by restore tests.

The effect journal records at least: task ID, stable effect ID, idempotency key, effect type, start time, outcome state (`PREPARED`, `IN_FLIGHT`, `COMMITTED`, `OUTCOME_UNKNOWN`, `COMPENSATED`, `NOT_COMMITTED`), provider reference and reconciliation evidence. `NOT_COMMITTED` means the provider or an authoritative effect ledger confirmed that the original request did not commit; it is a known outcome, not an unknown one. A new provider attempt is allowed only while the task's retry policy permits it and the original request fingerprint is available. A reconciliation-only claim beyond the attempt ceiling may resolve an existing effect but may not prepare or start a new external effect. A crash between external success and local checkpoint commit must leave enough information to reconcile without blindly repeating the action.

Redis may accelerate dispatch and transient coordination. A reconciler must rebuild dispatch signals from PostgreSQL after Redis loss. Redis loss must not lose accepted tasks or their authoritative state.

## Verification gates

- Verify Android and Server Desktop submit/query tasks only through the authenticated server API/Bridge and cannot create authoritative task state offline.
- Verify Server Desktop does not launch or supervise the Mother Core.
- Enqueue a task, terminate Core, restart, and verify pending work is recovered without duplicate logical effects.
- Submit the same idempotency key concurrently and verify one logical task.
- Claim work and verify the returned typed result contains a usable lease token and expiry.
- Expire a lease and prove the stale worker cannot checkpoint or complete.
- Crash after an external effect succeeds but before checkpoint commit; verify the effect journal enters `OUTCOME_UNKNOWN` and reconciliation prevents a duplicate side effect.
- Cancel during an in-flight effect; verify lease fencing, outcome reconciliation and truthful terminal state.
- Simulate Redis loss/flush in Stage 1 Server Mother and prove PostgreSQL task state is intact and dispatch is rebuilt.
- Verify server-authoritative task classes remain pending/blocked during server outage.
- Verify Android packages no PostgreSQL/Redis/arq server adapters and Server Desktop contains no local Mother Core runtime.

No implementation claim is made until these tests run against actual adapters.
