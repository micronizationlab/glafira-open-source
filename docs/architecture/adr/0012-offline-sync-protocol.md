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
