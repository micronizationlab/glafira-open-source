# GLAFIRA 041 — production authority and persistence Owner decision packet

**Issue:** #1129  
**Status:** OWNER DECISION REQUIRED — NO PRODUCTION ENGINE OR TOPOLOGY SELECTED  
**Scope:** Documentation only.

## 1. Fixed Stage 1 boundary

- Mother Core is server-hosted and server-authoritative.
- Android and GLAFIRA Server Desktop are authenticated clients.
- Bridge/API is a transport boundary, not an authority.
- Client-side cache, outbox and Core Lite cannot silently become Mother Core authority or fail over into authority.
- Core Lite is dev/test evidence only and is not a production deployment claim.

This boundary is not reopened by the options below.

## 2. Decisions still required

| Decision | Candidate choices to evaluate | Evidence required before Owner selection | Current status |
|---|---|---|---|
| Production persistence engine | SQLite, PostgreSQL or another explicitly named engine | Transaction isolation, durable commit semantics, backup/restore, concurrency, operational recovery, migration and security evidence | NOT SELECTED |
| Writer topology | One active Mother Core writer; active/standby; multiple active instances | Authority ownership, leader/lease semantics, failure detection, split-brain analysis and operational recovery | NOT SELECTED |
| Fencing and epochs | No multi-instance operation; or a defined monotonically increasing authority epoch with fencing | Stale-writer rejection at every mutation boundary, lease expiry, epoch persistence, restart and partition tests | NOT SELECTED |
| Commit authority | Single transaction boundary within the chosen persistence engine; or a documented cross-resource saga | Exact mutation/receipt/audit/notification ordering, rollback and idempotent replay evidence | PARTIALLY EVIDENCED IN CORE LITE ONLY |
| Backup and restore | Single-writer consistent snapshot; or coordinated multi-instance snapshot | RPO 24h / RTO 8h evidence, restore verification, key custody, notification and authority fencing during restore | CORE LITE EVIDENCE ONLY |
| Migration and rollback | Controlled one-time migration; staged migration; or other explicit method | Schema compatibility, integrity verification, rollback window, old/new authority exclusion and recovery rehearsal | NOT SELECTED |

## 3. Topology distinctions

### Option 1 — single active writer

One production Mother Core instance owns all authority writes. A restart or outage makes the service unavailable until the same authority is recovered. This is not active/active. A second process must not accept writes merely because it can reach the database.

Required evidence: process ownership, durable commit, restart behavior, backup/restore, single-writer lock and explicit refusal of a second writer.

### Option 2 — active/standby

One active instance owns writes; a standby may become active only through an explicit, durable handoff. A heartbeat or network reachability check alone is not sufficient.

Required evidence: lease/epoch design, stale active process fencing, atomic promotion, split-brain prevention, promotion and rollback tests, and proof that the old writer cannot commit after handoff.

### Option 3 — multiple active writers

More than one instance may accept writes. This requires a fully specified shared authority and persistence model, transaction isolation, idempotency, monotonic epoch/fencing and stale-writer rejection across every mutation path. This is not implied by the current Stage 1 client architecture.

Required evidence: adversarial concurrent-writer and partition tests, fencing enforcement at the persistence boundary, audit/notification consistency, failover, restore and replay tests.

No option is selected by this packet.

## 4. Persistence options — neutral evidence checklist

| Candidate | Evidence to collect | Questions that remain open |
|---|---|---|
| SQLite | WAL/locking behavior, durable sync settings, filesystem semantics, backup snapshot method, single-writer behavior, restore and corruption recovery | Can the production workload and operational recovery model be supported without introducing an unapproved multi-writer topology? |
| PostgreSQL | Isolation and commit semantics, role/credential model, backup/PITR, failover, fencing and connection-pool behavior | Which topology is actually required, and how is authority ownership enforced across instances? |
| Other engine | Exact product/version, license, transaction semantics, operations, backup/restore and migration evidence | Why is it required over existing candidates, and what new operational/security boundary does it add? |

The table is not a ranking. No database is recommended or selected here.

## 5. Required cross-cutting invariants

- No stale or unfenced process may commit an authoritative mutation.
- A successful operation receipt must correspond to a durable committed mutation.
- Audit and notification obligations must not claim success before the authority commit boundary.
- Retries and replays must be idempotent and bound to the same Owner/Device/session/action/target context.
- Backup and restore must preserve or explicitly invalidate authority, session, policy revision and idempotency state as defined by the accepted contract.
- A restore or promotion must not create two valid writers.
- Client caches/outboxes remain non-authoritative.
- Production claims require exact deployment and recovery evidence, not Core Lite-only tests.

## 6. Owner decisions required

1. Select a production persistence engine only after the evidence checklist is complete.
2. Select the writer topology: single active writer, active/standby, or multiple active writers.
3. If more than one instance may become active, explicitly select the lease/epoch/fencing contract and stale-writer rejection boundary.
4. Select backup/restore and migration/rollback procedures consistent with the chosen engine and topology.

Until those choices are recorded, no production adapter, schema migration, deployment topology, database, fencing mechanism or epoch behavior is authorized.

## 7. Effect on GLAFIRA 041

- Stage 1 server-authoritative Mother Core boundary: FIXED.
- Production persistence engine: NOT SELECTED.
- Production writer topology: NOT SELECTED.
- Epoch/fencing/multi-instance semantics: NOT SELECTED.
- Core Lite evidence: dev/test only.
- GLAFIRA 041: INCOMPLETE.
- DeepSeek control review: NOT_PERFORMED.
- 047 and 042: remain paused.
