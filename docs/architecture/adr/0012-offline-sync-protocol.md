# ADR-0012 — Stage 1 Offline Synchronization Protocol

- **Status:** Accepted by project owner
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0010, ADR-0011, ADR-0013; contracts v1/v2

## Context and requirements

Android must remain useful while Windows Core Lite is unavailable and safely reconcile eligible shared changes after reconnect. Delivery may be duplicated, delayed, reordered or interrupted. A transport response is not proof of durable acceptance.

## Decision

Stage 1 uses a versioned durable Operation Log, at-least-once delivery, stable operation identity, idempotent processing, per-operation durable acknowledgement and tombstones.

Each operation includes stable operation ID and idempotency key; owner/device/session references (never credentials); domain/aggregate ID, operation type and schema version; bounded typed payload or content reference and payload hash; causal/base-version metadata where required; expiry and correlation/causation IDs. Wall-clock timestamps alone never establish authority or resolve conflicts.

**Durable ACK:** Core Lite acknowledges only after operation outcome, idempotency result and required domain changes commit durably in one transaction. Android retains the operation until that ACK is verified. Lost/unknown ACK is resolved by querying status with the same idempotency key; retry never creates a new side effect.

**Tombstones:** synchronized deletion creates durable tombstones. Stale clients cannot replay pre-deletion writes as live records. Tombstones remain until relevant cursors advance or are invalidated by retention policy. Clients below the retained cursor floor must perform atomic full resynchronization.

**Conflict policy:** append-only dialogue/events are preserved and deduplicated; independent settings fields merge only under explicit rules; competing user-authored content is preserved for resolution unless a tested merge exists; tasks, identity, permissions and device trust use Core-authorized transitions, never generic CRDT/LWW. No universal last-write-wins.

The initial retry/idempotency validity horizon remains 90 days. Idempotency outcomes are retained for at least that horizon. Expired uncertain operations are reconciled, never automatically replayed as new effects. Preserve the approved Android 1 MiB configurable outbox limit and queue-full behavior. Rejected operations move to durable visible quarantine, not silent deletion. Large binary payloads are outside the base operation log.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Operation Log + durable ACK + tombstones | Recoverable, idempotent, portable across SQLite/PostgreSQL | Requires explicit schemas/cursors/retention | Selected; consistent with existing sync semantics |
| Best-effort REST calls | Simple | Lost responses and duplicate effects | Rejected |
| Generic CRDT/LWW | Some collaborative edits simplify | Unsafe for security/task domains | Rejected |
| Disable offline queue | Simple | Fails reconnect acceptance | Rejected |

## Component and license evidence

Stage 1: SQLite transactions in Core Lite and durable Android-local outbox behind repository interfaces. Stage 2: PostgreSQL authoritative journal/task store; Redis/Valkey is optional ephemeral coordination only. REST handles commands/queries; WebSocket may deliver live updates. No CRDT dependency is selected.

## Consequences

**Positive:** retries do not duplicate accepted side effects; stale deletes cannot silently resurrect; semantics survive database migration.

**Trade-offs:** requires versioning, durable receipts, cursor management and quarantine.

**Security/privacy:** revalidate session, device revocation and permissions at processing time; never persist secrets in payloads, logs or journal.

**Resource/cost:** bounded SQLite batches; no Redis/cloud queue/paid service required in Stage 1.

## Validation and acceptance criteria

Test duplicate/reordered/interrupted delivery; lost ACK and same-key retry; unknown-outcome lookup; crash after commit before response; tombstone anti-resurrection; cursor-floor rejection; atomic full resync; permission revocation while queued; 90-day expiry; outbox full; process restart.

## Migration and exit strategy

Keep envelopes, IDs, idempotency, receipts and cursor rules storage-independent. Stage 2 migrates durable records to PostgreSQL with verified import/replay. Redis/Valkey never becomes source of truth. Contract changes require versioning and compatibility tests.

## Approval

- Owner decision: Explicitly approved with the audit recommendations on 2026-12-06.
- Conditions: Supersedes only conflicting Stage 1 deployment assumptions; compatible existing sync invariants remain.

## Full-resynchronization snapshot transfer — Issue #423

**Decision:** use a temporary, immutable SQLite database snapshot and serve it through bounded, authenticated pages. A live-table query on every page is not acceptable: concurrent writes could otherwise move records between pages. A long-lived read transaction held across HTTP requests is also not acceptable because it can retain WAL pages and interfere with checkpointing.

### Snapshot creation and resource boundary

- Snapshot creation is on demand, initiated by an authenticated Bridge request. It is not a daemon, scheduler, or continuously running worker.
- In one short-lived SQLite read transaction, materialize only the allowlisted project/task entity projections and retained tombstone metadata into a separate temporary SQLite database. Capture the watermark and feed generation in that same source transaction.
- Stream source rows with bounded `fetchmany(256)` batches. The source read transaction ends when materialization completes; it is never held open while the client downloads pages.
- Store only the sanitized projection (not the full Core database or private/unrelated tables) inside the Core Lite protected data directory. The temporary database inherits the directory's protection and is never exposed as a file download or path.
- At most one snapshot build may run at a time. Bound the number of retained snapshots and reject new creation when the configured disk budget or free-space reserve would be exceeded. Do not evict a non-expired snapshot that is actively being transferred.
- Snapshot lifetime is 30 minutes. The token is unguessable and bound to the requesting trusted device; every page request revalidates the current device session and read permission. Revoked/expired sessions cannot continue.
- No background cleanup process is required: expire and remove stale snapshots during Core startup and opportunistically on snapshot creation/page access. Shutdown must close snapshot connections. Expired tokens return an explicit restart-required response.
- Each page is independently bounded by both record count and a 4 MiB serialized-response ceiling. Use deterministic keyset pagination over the immutable copy; never use OFFSET over mutable live tables.
- Responses use `Cache-Control: no-store`. Only the existing allowlisted project/task fields and tombstone metadata may be returned.

### Consistency and client completion

- Snapshot ID, feed generation and watermark are captured from the same backup. Every page is tied to that exact snapshot and watermark.
- Concurrent Core Lite writes after backup creation do not alter any page. After the client finishes the snapshot, it resumes incremental change delivery from the captured watermark.
- Android stages all pages separately. It must not publish partial pages. It verifies the complete transfer and atomically replaces its shared-data cache and cursors only after the final page is received.
- Preserve every server-side tombstone and existing stale-write rejection. The snapshot protocol does not authorize tombstone reclamation or change the 90-day operation/idempotency horizon.
- An interrupted transfer may resume with the same valid snapshot token. If the snapshot expires, the client discards the incomplete staging state and starts a new full snapshot; incomplete state is never promoted.

### Alternatives rejected

- **Read live tables independently for each page:** rejected because concurrent inserts, updates and deletes can cause skipped or duplicated records.
- **Hold one SQLite read transaction across the whole transfer:** rejected because a slow/offline client could keep a read snapshot open for minutes, retain WAL pages and increase disk use or checkpoint pressure.
- **Return all tombstones in one response or simply raise/remove the 4 MiB cap:** rejected because response size remains unbounded as deletion history grows.
- **Run a permanent snapshot worker:** rejected because the operation is exceptional and on-demand; a resident process adds idle resource cost without improving correctness.

### Resource and failure requirements

The expected incremental disk cost is one temporary copy of the Core Lite database for each retained snapshot; this is the principal cost and must be checked before creation. CPU and disk I/O are paid only during snapshot creation. Page delivery reads the immutable copy in bounded batches; it must not allocate the entire snapshot in process memory. If storage capacity, backup integrity, authorization, or page-size checks fail, fail closed and leave the current Core database and client state unchanged.

Validation must include more than 32,768 retained tombstones; empty and populated live datasets; writes/deletes during backup and during page delivery; duplicate page retry; interrupted/resumed transfer; expiry and restart; authorization revocation between pages; disk-budget exhaustion; malformed/foreign snapshot tokens; bounded response bytes and memory; and cleanup after completion/expiry.
