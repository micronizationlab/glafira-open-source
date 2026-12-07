# ADR-0018 — Stage 1 Offline Sync Protocol Refinement

- **Status:** Proposed — requires explicit owner acceptance
- **Date:** 2026-12-07
- **Decision owner:** Repository owner
- **Supersedes:** none; refines ADR-0012 and LOCAL_FIRST_SYNC_SEMANTICS.md where field/state detail is missing
- **Related:** ADR-0012, ADR-0013, ADR-0017, Contracts v1/v2

## Context

ADR-0012 and LOCAL_FIRST_SYNC_SEMANTICS.md already define durable operation delivery, idempotency, acknowledgement, tombstones and conflict classes. This ADR makes the wire envelope and client state transitions explicit so the implementation and contract tests can assert the same rules. It does not approve a third-party sync library.

## Decision proposed

Every server-bound operation has a durable client record with at least:

| Field | Meaning |
|---|---|
| operation_id | Globally unique, stable ID for the logical operation; never changes on retry |
| idempotency_key | Stable key scoped by authenticated owner/device and operation endpoint; same key and same canonical request fingerprint replay the prior outcome |
| device_id | Enrolled device identity reference; never a bearer token or secret |
| schema_version | Explicit version of the operation envelope and payload schema |
| payload_hash | Hash of canonicalized typed payload bytes; secrets and raw credentials are prohibited from payload |
| causal_metadata | Base entity version and/or logical sequence/vector/causation metadata required by the domain; wall-clock time alone is insufficient |
| ack_state | Durable client/server processing state described below |

Correlation/causation IDs, operation type, aggregate/entity reference, creation/expiry metadata and bounded typed payload are also carried where the owning contract requires them. Authenticated owner/session context is supplied by the transport, not copied into the payload as credentials.

## Acknowledgement state machine

Client outbox states:

- **PENDING:** durably queued locally; never yet submitted.
- **IN_FLIGHT:** submitted; no durable terminal result is known.
- **OUTCOME_UNKNOWN:** request may have committed but response/ACK was lost; query status before retrying side effects.
- **ACKED_COMMITTED:** Mother Core confirms the operation and its domain effect are durably committed.
- **ACKED_REJECTED:** Mother Core durably records a terminal rejection and reason; client must move the item into durable, user-visible quarantine.
- **EXPIRED:** retry validity window ended without a terminal outcome; no automatic replay; require owner review or explicit resubmission as a new operation.

Server-side durable outcome states include COMMITTED and REJECTED, keyed by operation_id and idempotency_key with request fingerprint. The server writes the domain mutation, idempotency outcome and durable receipt in one transaction before returning ACK.

**Deletion rule:** the client removes an operation from the active outbox only after it verifies a durable terminal ACK for that exact operation. A committed ACK permits removal after the local ACK state is durably recorded. A rejected ACK requires a durable move to quarantine before active outbox capacity is released. A transport receipt, HTTP 2xx before durable commit, timeout, connection reset or unknown outcome is not an ACK. No silent deletion.

Retries preserve operation_id, idempotency_key, device_id, schema_version and payload_hash. An altered payload is a new operation with a new ID/key. Unknown outcomes are queried before retry; if retry is permitted, use the same idempotency key.

## Tombstones

Deletion of a synchronized entity is represented by a durable, versioned tombstone with entity ID, deletion operation ID, authoritative commit/version and retention/cursor metadata. A tombstone prevents stale clients from resurrecting pre-deletion state. Tombstones are retained until all supported cursors have advanced beyond the deletion or a controlled retention/full-resync policy invalidates them. A client below the retained cursor floor performs atomic full resynchronization before replaying eligible operations. Tombstones are not ordinary soft-delete flags that can be overwritten by an old update.

## Conflict classes

1. **Append-only events:** deduplicate by stable event ID; preserve accepted events.
2. **Independent fields:** merge only fields explicitly declared independent by the domain schema; validate aggregate invariants after merge.
3. **Low-risk scalar preferences:** LWW only when the owning schema opts in and defines deterministic tie-breaking and provenance.
4. **User-authored content:** preserve concurrent versions and request resolution unless a tested domain-specific merge is approved.
5. **Tasks, identity, sessions, device trust, permissions, financial/economic records and audit:** no generic LWW/CRDT; apply authoritative server-side state transitions and append-only audit.
6. **Deletion:** tombstone wins over stale pre-deletion updates; resurrection requires a new explicit create operation and authorization.

No universal merge algorithm is approved. The server revalidates current device/session/permission state at commit time, not only when the client queued the operation.

## Alternatives

- Best-effort REST with client-side deletion: loses operations on dropped responses. Rejected.
- Generic LWW/CRDT for every entity: unsafe for authority/security domains. Rejected.
- At-least-once delivery with idempotent server processing and per-operation durable ACK: selected by this proposal as the refinement of ADR-0012.
- Third-party sync framework: defer pending proof of protocol compatibility, auth integration, data ownership and platform support.

## Consequences and acceptance tests

Required tests: duplicate request; same key/different payload rejection; reordered delivery; lost ACK after commit; server crash before/after transaction commit; status query; retry after unknown outcome; durable rejected quarantine; client restart; tombstone anti-resurrection; cursor below retention floor; expired retry; device revocation while queued; outbox full without truncation.

The protocol remains independent of Room, SQLite, SyncForge, Syncular or offline-sync-sdk. Those are replaceable adapters, not authorities.

## Approval

No owner acceptance is recorded in this proposal. ADR-0012 remains the accepted baseline until this refinement is accepted.
