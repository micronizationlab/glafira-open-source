# GLAFIRA 041 — production authority and persistence Owner decision packet

**Issue:** #1129
**Status:** OWNER DECISION REQUIRED — NO NEW PRODUCTION ENGINE OR TOPOLOGY SELECTED
**Scope:** Documentation only.

## 1. Fixed Stage 1 boundary

- Mother Core is server-hosted and server-authoritative.
- Android and GLAFIRA Server Desktop are authenticated clients.
- Bridge/API is a transport boundary, not an authority.
- Client-side cache, outbox and Core Lite cannot silently become Mother Core authority or fail over into authority.
- Core Lite is dev/test evidence only and is not a production deployment claim.

The current normative architecture baseline is ADR-0010. The older `docs/architecture/ANDROID_BACKEND_BOUNDARY.md` is retained only as historical/conflicting context and is not a normative authority reference for this packet.

This boundary is not reopened by the options below.

## 2. Decisions still required

| Decision | Candidate choices to evaluate | Evidence required before Owner selection | Current status |
|---|---|---|---|
| Production persistence engine | ADR-0010 records PostgreSQL as the Stage 1 server-side architectural baseline. A departure to SQLite or another engine requires an explicit Owner decision and ADR reconciliation. | Transaction isolation, durable commit semantics, backup/restore, concurrency, operational recovery, migration and security evidence | BASELINE RECORDED; production implementation/approval NOT CLOSED |
| Writer topology | One active Mother Core writer; active/standby; multiple active instances | Authority ownership, failure detection, handoff/fencing contract, split-brain analysis and operational recovery | NOT SELECTED |
| Fencing and epoch model | No multi-instance operation; or an explicitly selected fencing model. Epoch representation, monotonicity and mechanism remain open. | Stale-writer rejection at every mutation boundary across handoff, restart and partition; lease expiry only if selected; persistence and adversarial tests | NOT SELECTED |
| Commit authority | Single transaction boundary within the chosen persistence engine; or a documented cross-resource saga | Exact mutation/receipt/audit/notification ordering, rollback and idempotent replay evidence | PARTIALLY EVIDENCED IN CORE LITE ONLY |
| Backup and restore | Engine/topology-appropriate consistent snapshot and restore model | RPO 24h / RTO 8h evidence, restore verification, key custody, notification and authority fencing during restore | CORE LITE EVIDENCE ONLY |
| Migration and rollback | Controlled one-time migration; staged migration; or other explicit method | Schema compatibility, integrity verification, rollback window, old/new authority exclusion and recovery rehearsal | NOT SELECTED |

## 3. Topology distinctions

### Option 1 — single active writer

One production Mother Core instance owns all authority writes. A restart or outage makes the service unavailable until the same authority is recovered. This is not active/active. A second process must not accept writes merely because it can reach the database.

Required evidence: process ownership, durable commit, restart behavior, backup/restore, single-writer enforcement and explicit refusal of a second writer.

### Option 2 — active/standby

One active instance owns writes; a standby may become active only through an explicit, durable handoff. A heartbeat or network reachability check alone is not sufficient.

Required evidence: the Owner-selected handoff/fencing contract, stale active process rejection, atomic promotion, split-brain prevention, promotion and rollback tests, and proof that the old writer cannot commit after handoff. The mechanism and any epoch representation remain undecided until selected.

### Option 3 — multiple active writers

More than one instance may accept writes. This requires a fully specified shared authority and persistence model, transaction isolation, idempotency, a selected fencing contract and stale-writer rejection across every mutation path. No particular epoch representation or monotonicity rule is preselected by this packet. This is not implied by the current Stage 1 client architecture.

Required evidence: adversarial concurrent-writer and partition tests, fencing enforcement at the persistence boundary, audit/notification consistency, failover, restore and replay tests.

No option is selected by this packet.

## 4. Persistence options — evidence checklist

ADR-0010 records PostgreSQL as the Stage 1 server-side baseline and restricts SQLite to client-local cache/drafts/outbox or migration-source roles. This packet does not reselect PostgreSQL or authorize implementation. Any departure from ADR-0010 requires an explicit Owner decision and corresponding ADR reconciliation.

| Candidate | Evidence to collect | Questions that remain open |
|---|---|---|
| PostgreSQL — current ADR-0010 baseline | Isolation and commit semantics, role/credential model, backup/PITR, failover, fencing and connection-pool behavior | Which production topology is required, and how is authority ownership enforced across instances? |
| SQLite — departure from current baseline | WAL/locking behavior, durable sync settings, filesystem semantics, backup snapshot method, concurrency and single-writer behavior, restore and corruption recovery | What explicit Owner decision and ADR change would authorize this departure, and can the required workload/recovery model be met without an unapproved multi-writer topology? |
| Other engine — departure from current baseline | Exact product/version, license, transaction semantics, operations, backup/restore and migration evidence | Why is it required over the current baseline, what Owner decision/ADR change is needed, and what new operational/security boundary does it add? |

The table is not a ranking and does not authorize a database or production adapter change.

## 5. Required cross-cutting invariants

- No stale or unfenced process may commit an authoritative mutation.
- A successful operation receipt must correspond to a durable committed mutation.
- If a protected mutation requires an audit record, failure to durably commit that audit record must fail closed: no protected state transition, no success receipt and no success response.
- Audit and notification obligations must not claim success before the authority commit boundary.
- Retries and replays must be idempotent and bound to the same Owner/Device/session/action/target context.
- Backup and restore must preserve or explicitly invalidate authority, session, policy revision and idempotency state as defined by the accepted contract.
- A restore or promotion must not create two valid writers.
- Client caches/outboxes remain non-authoritative.
- Production claims require exact deployment and recovery evidence, not Core Lite-only tests.

## 6. Owner decisions required

1. Confirm the production persistence baseline and whether any departure from ADR-0010 is authorized.
2. Select the writer topology: single active writer, active/standby, or multiple active writers.
3. If more than one instance may become active, select the handoff/fencing contract and stale-writer rejection boundary; epoch representation and monotonicity must be explicitly decided rather than assumed.
4. Select the commit authority transaction model: one durable transaction boundary or a cross-resource saga, including the fail-closed audit rule.
5. Select backup/restore and migration/rollback procedures consistent with the chosen engine and topology.

Until those choices and evidence are recorded, no production adapter, schema migration, deployment topology, database departure, fencing mechanism or epoch behavior is authorized.

## 7. Effect on GLAFIRA 041

- Stage 1 server-authoritative Mother Core boundary: FIXED.
- ADR-0010 PostgreSQL architectural baseline: RECORDED; production implementation approval/evidence: OPEN.
- Production writer topology: NOT SELECTED.
- Epoch/fencing/multi-instance semantics: NOT SELECTED.
- Commit authority transaction model: NOT SELECTED.
- Fail-closed audit durability: REQUIRED INVARIANT.
- Core Lite evidence: dev/test only.
- GLAFIRA 041: INCOMPLETE.
- DeepSeek control review: NOT_PERFORMED.
- 047 and 042: remain paused.
