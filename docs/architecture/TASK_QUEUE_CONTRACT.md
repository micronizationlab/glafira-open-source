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

Profile selection is explicit at Core startup. No implicit fallback from local to remote execution is allowed. Mother Local must start with networking disabled and PostgreSQL/Redis absent.

## Interface responsibilities

The language-neutral interface exposes these operations (names may be adapted to idiomatic APIs without changing semantics):

- enqueue(task, idempotency_key): persist acceptance before acknowledging.
- claim(worker_id, lease_duration): atomically claim eligible work.
- heartbeat(task_id, lease_token): renew a valid lease.
- checkpoint(task_id, lease_token, checkpoint): persist a resumable checkpoint.
- complete(task_id, lease_token, result_reference): commit terminal success exactly once.
- fail(task_id, lease_token, error_class, retry_policy): persist failure and bounded retry schedule.
- cancel(task_id, actor, reason): record cancellation; irreversible in-flight steps follow HUMAN_HOLD/compensation policy.
- get(task_id) and list(filter, cursor): query durable task state.

The interface returns typed outcomes, not Redis keys, asyncio objects, SQLAlchemy sessions or vendor-specific exceptions.

## Required invariants

1. Persist before acknowledge: accepted tasks survive process restart.
2. Idempotency: repeated submission with the same key returns the existing task or deterministic conflict; never duplicates side effects.
3. Lease fencing: stale workers cannot checkpoint or complete after a newer lease is issued.
4. Checkpointed recovery: restart resumes from the last committed checkpoint, not from an uncertain side effect.
5. Bounded retries: attempts, timeout, backoff and terminal failure are persisted and capped by task class.
6. No Redis authority: loss/flush/unavailability of Redis cannot delete accepted task records, checkpoints or results.
7. Profile isolation: Mother Local code does not import, initialize or probe Redis/PostgreSQL adapters.
8. Explicit server authority: tasks requiring server-authoritative trust, entitlement or ledger decisions remain pending/blocked while Server is unavailable; local queueing does not fabricate approval.
9. Observability: state changes carry task ID, attempt, timestamps and safe error class; sensitive prompts/payloads are excluded from ordinary logs.

## Storage guidance

The local implementation stores task envelope, state, idempotency key, attempts, lease metadata, checkpoints, timestamps and safe error metadata in SQLite transactions. Large payloads/results are stored separately by existing data/backup contracts and referenced by opaque IDs. WAL and backup behavior must be covered by restore tests.

For Server Profile, PostgreSQL stores the same durable task envelope/state/checkpoints. Redis may accelerate dispatch and transient coordination. A reconciler must rebuild dispatch signals from PostgreSQL after Redis loss.

## Verification gates

- Start Mother Local with no network, PostgreSQL or Redis available.
- Enqueue a task, terminate Core, restart, and verify pending work is recovered exactly once.
- Submit the same idempotency key concurrently and verify one logical task.
- Expire a lease and prove the stale worker cannot checkpoint or complete.
- Simulate Redis loss/flush in Server Profile and prove PostgreSQL task state is intact and dispatch is rebuilt.
- Verify server-only task classes remain pending/blocked during Server outage.
- Verify dependency graphs for Android and Mother Local contain no PostgreSQL/Redis/arq packages.

No implementation claim is made until these tests run against actual adapters.
