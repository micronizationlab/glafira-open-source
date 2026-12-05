# Client ↔ Server Synchronization Semantics

**Status:** synchronization contract proposal aligned with the owner-approved Stage 1 server-hosted topology (2026-12-05).

**Normative references:** P0.1_CANONICAL_ADR_AND_TOPOLOGY.md; ADR-0001 through ADR-0009 where applicable; the API/Bridge and domain contracts that own each replicated entity.

> **STAGE 1 TOPOLOGY.** GLAFIRA Android and GLAFIRA Server Desktop are authenticated clients of the server-hosted Mother Core. The server is the authority for server-owned/shared state. Neither client contains an independent authoritative Mother Core. Client cache, drafts and outbox entries are not competing sources of truth. There is no automatic authority failover while the server is unavailable.

## 1. Separate synchronization concerns

- **Domain/data contracts** define entity meaning, ownership, classification, provenance, retention, deletion and authority.
- **API/Bridge contracts** define authenticated delivery, operation identity, schema versions, cursors, acknowledgements, retry and reconciliation.
- **Persistence/backup contracts** define authoritative storage, migrations, backup/restore and integrity. Backup is not synchronization.

Do not infer authority or merge semantics from a transport, database or cache implementation.

## 2. Authority and ownership

The server-hosted Mother Core is authoritative for server-owned identity, account/device registry, policy, permissions, tasks, shared memory/data, audit records, model/agent orchestration and domain-specific transitions.

Clients may maintain:
- transient UI/navigation state;
- explicitly permitted, freshness-bounded read-only cache;
- local drafts;
- bounded pending/outbox operations only where the owning contract explicitly permits them;
- device-bound credentials protected by the operating system.

These local records do not become authoritative server state until accepted and durably committed by the server. Android and Server Desktop do not resolve conflicts by independently declaring themselves the winner.

Domain-specific authority remains mandatory. Financial ledger postings, identity, credentials, permissions, device trust, entitlements and privileged task lifecycle must use their owning server-side state machines and audit rules, not generic merge algorithms.

## 3. Change/operation envelope

Each operation submitted for server processing should carry, as defined by the API contract:

- stable operation/event ID;
- entity/type ID and schema version;
- authenticated account and device/session context (credentials are not embedded in the payload);
- operation type and typed payload/reference;
- creation time as informational metadata, not sole ordering authority;
- idempotency key for side effects;
- expiry/validity information where applicable;
- integrity/authentication metadata required by the transport.

Receivers validate schema, account/device scope, authorization, domain invariants and payload bounds. Wall-clock timestamps alone are insufficient to establish causal order. Do not invent exact wire fields or cryptographic envelope details here; those belong in the API/Bridge contract.

## 4. Conflict classes and merge policy

Classify each entity by domain before selecting a conflict strategy:

- **Immutable append-only events:** preserve valid events and deduplicate by stable event ID.
- **User-authored content:** preserve competing versions and request resolution unless a domain-specific merge is proven safe.
- **Independent fields:** field-level merge only where the entity contract explicitly defines compatible fields and invariants.
- **Scalar preferences:** last-write-wins only for explicitly designated low-risk fields with deterministic tie-breaking and visible provenance.
- **Personal memory, project context and shared user data:** apply the versioned operation/change protocol and entity-specific merge rules; do not overwrite a whole record merely because one client has a later timestamp.
- **Identity, credentials, permissions, device trust, entitlements, token ledger, audit events and task lifecycle:** no generic CRDT or last-write-wins. Use authoritative domain transitions and append-only audit/event history where applicable.
- **Deletion:** define tombstones, authorization, retention and resurrection prevention in the owning entity contract.

No universal conflict algorithm is approved. CRDT is deferred unless a later domain-specific review demonstrates a collaborative-editing need. Last-write-wins is never a universal fallback.

## 5. Offline and reconnect behavior

When the server is unavailable, a client may continue only work that does not require server authority:

1. retain permitted UI/navigation state;
2. read explicitly permitted, freshness-bounded cache;
3. create/edit local drafts;
4. queue only operations whose contracts define bounded durable storage, expiry, replay safety and revalidation.

Server-owned tasks, policy decisions, model orchestration, account/device administration, payments, entitlement changes and other authoritative operations remain pending or unavailable. The client must not report them as completed.

On reconnect:

1. authenticate and revalidate account, device and session;
2. exchange supported schema versions and cursors where defined;
3. submit pending operations with stable IDs and idempotency keys;
4. validate authorization and current domain policy at execution time;
5. deduplicate repeated delivery and detect gaps/incompatible versions;
6. commit accepted operations transactionally in the owning server service;
7. return durable acknowledgement and authoritative status;
8. advance client outbox/cursor state only after acknowledgement is verified.

A revoked device cannot submit new privileged changes. Unknown outcomes must be queried before retrying side effects. Do not use a client timestamp as proof that a change is newer or more authoritative.

## 6. Durable acknowledgement and outbox contract

Delivery may be at-least-once; processing of side effects must be idempotent.

- The sender retains an operation in its durable outbox until the server acknowledges that specific operation after durable commit.
- A transport receipt or HTTP response before durable commit is not a commit acknowledgement.
- The server authenticates and authorizes the sender, validates schema/integrity/domain invariants, deduplicates by operation ID, commits the operation and required state, then returns the committed operation ID and authoritative result/status.
- If an acknowledgement is lost or the outcome is unknown, the sender retries the same idempotency key or queries status; the server must not duplicate the side effect.
- The sender must not silently discard an operation already transmitted but not acknowledged.
- Cancellation after submission is a new authorized cancellation request; it is not local deletion of the submitted operation.
- Batch acknowledgements must identify each committed operation.
- Retry policy must be bounded, observable and safe; dead-letter/quarantine and reconciliation behavior must be defined in the API contract.

Exact retry intervals, outbox size, batch limits, cursor format and retention are open contract details. Historical values in the former two-local-Core design (including the 1 MiB queue cap and 90-day local journal) are not automatically carried into the server-hosted topology.

## 7. Client behavior and user-visible status

Clients must distinguish at least:
- local draft;
- queued for server;
- submitted / outcome pending;
- accepted or running;
- awaiting user confirmation;
- completed (server-confirmed);
- failed;
- cancelled;
- needs reconciliation;
- cached/stale data.

Use the exact state machine defined by the owning task/API contract; this list is a conceptual minimum, not a wire enum. Never display a server operation as completed based only on local model output, a send attempt or a transport receipt.

Successful synchronization may be shown as ordinary status. Errors, conflicts, expired credentials and unknown outcomes must be visible and actionable. Do not expose sensitive queue payloads in notifications or logs.

## 8. Security invariants

1. Server Mother Core owns authoritative server/shared state.
2. Client cache, drafts and outbox are not independent authorities.
3. Offline mode does not grant permissions or enable local authority failover.
4. Authentication and authorization are checked by the server at execution time, not inferred from device IDs or UI state.
5. Side effects are typed, scoped, idempotent and auditable.
6. Model output never bypasses authorization or confirmation.
7. Device revocation and credential expiry block future privileged submissions.
8. Keys and secrets are not included in synchronization payloads or ordinary logs.
9. Remote context is minimized and task-scoped under the approved data-sharing policy.
10. Backup/restore has separate integrity, authorization and recovery semantics.

## 9. Verification matrix

- duplicate, reordered, delayed and missing operation delivery;
- lost acknowledgement followed by retry with the same idempotency key;
- unknown outcome reconciliation without duplicate side effects;
- concurrent edits to each entity class under its declared merge policy;
- clock skew and device restart;
- deletion/tombstone behavior and stale-client resurrection attempt;
- schema-version mismatch and migration;
- device/session revocation while offline;
- permission changes between queueing and server execution;
- partial batch failure and durable per-operation acknowledgement;
- interrupted client/server process and reconnect;
- backup restore followed by operation reconciliation without duplicate or lost authoritative state;
- offline Android cannot mutate server-owned state or report server tasks as completed.

## 10. Decision gate

Before implementing synchronization for an entity, record:
- authoritative owner and permitted client operations;
- data classification, retention and deletion rules;
- schema/version and stable operation identity;
- idempotency and durable acknowledgement semantics;
- conflict/merge or append-only transition rules;
- offline queue eligibility, expiry and capacity;
- executable protocol vectors and failure tests.

A CRDT requires a separate domain-specific decision. Security/economic domains require explicit authoritative state transitions. Do not select a database or transport as a substitute for defining semantics.

## 11. Superseded legacy assumptions

The following statements from the earlier local-first/two-Core design are superseded for Stage 1:

- Android and Mother Desktop each having independent local authoritative Core/SQLite state;
- Mother Desktop being the authoritative local coordinator for shared data;
- Mother Desktop's 1 MiB Android outbox cap and 90-day local synchronization journal as binding Stage 1 server-client requirements;
- Mother Desktop winning shared-data conflicts regardless of timestamps;
- automatic Bridge synchronization between two local cores as the current system topology;
- a future server being an optional extension rather than the Stage 1 authority.

ADR-0005's earlier two-local-Core synchronization details must be retained only where explicitly compatible with the server-authoritative model and confirmed in the canonical baseline. No legacy rule may override the server authority or domain-specific contracts.

## 12. Open contract details

The following remain to be specified before implementation relies on them:
- exact API/Bridge operation envelope and event protocol;
- endpoint paths, authentication and authorization scopes;
- per-entity authority catalogue and conflict rules;
- cursor, ordering, idempotency and durable acknowledgement format;
- client outbox limits, retry/backoff, expiry and retention;
- cache freshness/retention and local draft policy;
- schema compatibility and migration;
- tombstone retention and deletion/resurrection policy;
- backup/restore interaction and disaster recovery.

This document records synchronization semantics and does not claim that the protocol or implementation exists.
