# Android ↔ Core Lite Synchronization Semantics

**Status:** synchronization semantics for the owner-approved Stage 1 Windows Core Lite topology (ADR-0010–ADR-0012, 2026-12-06). Stage 2 server migration notes are explicitly identified below.

**Normative references:** [ADR-0010](adr/0010-stage1-authority-model.md), [ADR-0011](adr/0011-core-lite-profile.md), [ADR-0012](adr/0012-offline-sync-protocol.md), [ADR-0013](adr/0013-device-pairing-and-session-model.md), and the API/Bridge and domain contracts that own each replicated entity. Conflicting Stage 1 deployment assumptions in ADR-0007 and earlier documents are superseded by ADR-0010–ADR-0016.

> **STAGE 1 TOPOLOGY.** Windows Desktop hosts the separate Python 3.12/FastAPI Core Lite process and its SQLite database. Core Lite is the sole authority for Stage 1 shared/project data, shared tasks, device enrollment, permissions, accepted operations and receipts. Android is an authenticated Bridge client; the Tauri/React Desktop shell is a presentation client to Core Lite over loopback. Neither client is an independent shared-data authority. There is no automatic authority failover while Windows Core Lite is unavailable. **STAGE 2** may move shared authority and persistence to full Mother Core/PostgreSQL behind the same versioned domain and operation semantics.


## Owner-approved three-state connectivity and local capability boundary — 2026-12-06

Android tracks internet availability separately from Windows Core Lite reachability:

1. **Core Lite reachable:** authenticated Bridge synchronization and Core-authoritative shared tasks are available.
2. **Internet available, owner server unreachable:** for Stage 1, this means the owner-operated Windows Core Lite host is unreachable. Android can still use the owner-only local credential vault, local settings, notes/drafts, permitted files and Android OS-authorized phone operations. Optional already-installed llama.cpp inference is device-local only. Cached Core Lite data is read-only; Core-dependent operations remain pending.
3. **No internet and no Core Lite connection:** the same permitted local capabilities remain available; queued Core Lite operations are retained for later reconciliation.

The Android credential vault is a device-local owner domain, not a replicated Core Lite secret store. Passwords, API keys and key material are never synchronized automatically, inserted into model context or persisted in ordinary operation logs. Any future cross-device vault transfer requires explicit owner opt-in and an end-to-end encrypted design. Local phone actions are executed through typed Android capabilities and OS permissions; they are not Core operations and do not require Core Lite to be online.

These local capabilities do not create a second shared Core or transfer authority for Core Lite-owned tasks, identity, sessions, permissions, shared memory or audit.

## Owner-approved three-state connectivity and local capability boundary — 2026-12-06

Android tracks internet availability separately from Windows Core Lite reachability:

1. **Core Lite reachable:** authenticated Bridge synchronization and Core-authoritative shared tasks are available.
2. **Internet available, Windows Core Lite unreachable:** Android can use the owner-only local credential vault, local settings, notes/drafts, permitted files and Android OS-authorized phone operations. Optional installed llama.cpp inference is device-local only. Cached Core Lite data is read-only; Core-dependent operations remain pending.
3. **No internet and no Core Lite connection:** the same permitted local capabilities remain available; queued Core Lite operations are retained for later reconciliation.

The Android credential vault is a device-local owner domain, not a replicated Core Lite secret store. Passwords, API keys and key material are never synchronized automatically, inserted into model context or persisted in ordinary operation logs. Any future cross-device vault transfer requires explicit owner opt-in and an end-to-end encrypted design. Local phone actions are executed through typed Android capabilities and OS permissions; they are not Core operations and do not require Core Lite to be online.

These local capabilities do not create a second shared Core or transfer authority for Core Lite-owned tasks, identity, sessions, permissions, shared memory or audit.

## Owner-approved retry validity window — 2026-12-06

The initial maximum retry-validity window for an Android-to-Core-Lite operation is **90 days**, as approved in ADR-0012. Core Lite retains idempotency outcomes for at least that retry horizon; idempotency records must not be deleted merely because content-bearing journal data reaches its retention limit. Android preserves the original operation ID, idempotency key and request fingerprint for retries during that window. After 90 days without a durable terminal outcome, the outbox item becomes EXPIRED and must not be replayed automatically; owner review or explicit re-submission creates a new operation. An unknown outcome must first be reconciled by operation/idempotency lookup before any new side effect is created.

## 1. Separate synchronization concerns

- **Domain/data contracts** define entity meaning, ownership, classification, provenance, retention, deletion and authority.
- **API/Bridge contracts** define authenticated delivery, operation identity, schema versions, cursors, acknowledgements, retry and reconciliation.
- **Persistence/backup contracts** define authoritative storage, migrations, backup/restore and integrity. Backup is not synchronization.
- Memory/project synchronization does not automatically replicate the bytes of referenced files or attachments. File bytes require a separate, explicitly user-initiated file-transfer operation with its own authorization, integrity, size, retention and retry rules; they are not silently copied as a side effect of syncing metadata.

Do not infer authority or merge semantics from a transport, database or cache implementation.

## 2. Authority and ownership

Windows Core Lite is authoritative in Stage 1 for owner/device identity, device registry, policy, permissions, shared tasks, shared memory/data, audit records, model/agent orchestration boundaries and domain-specific transitions. Stage 2 moves these shared domains to full Mother Core through an explicitly tested migration.

Clients may maintain:
- transient UI/navigation state;
- explicitly permitted, freshness-bounded read-only cache;
- local drafts;
- bounded pending/outbox operations only where the owning contract explicitly permits them;
- device-bound credentials protected by the operating system.

These local records do not become authoritative shared state until accepted and durably committed by Core Lite. Android and the Desktop presentation shell do not resolve conflicts by independently declaring themselves the winner.

Domain-specific authority remains mandatory. Financial ledger postings, identity, credentials, permissions, device trust, entitlements and privileged task lifecycle must use their owning Core-side state machines and audit rules, not generic merge algorithms.

## 3. Change/operation envelope

Each operation submitted to Core Lite for processing should carry, as defined by the API contract:

- stable operation/event ID;
- entity/type ID and schema version;
- authenticated account and device/session context (credentials are not embedded in the payload);
- operation type and typed payload/reference;
- creation time as informational metadata, not sole ordering authority;
- idempotency key for side effects;
- expiry/validity information where applicable;
- integrity/authentication metadata required by the transport.

Receivers validate schema, account/device scope, authorization, domain invariants and payload bounds. Wall-clock timestamps alone are insufficient to establish causal order. Include a base version, logical clock, causal metadata or equivalent ordering information sufficient for Core Lite to distinguish causally ordered updates from concurrent edits. Exact wire fields and cryptographic envelope details belong in the API/Bridge contract.

## 4. Conflict classes and merge policy

Classify each entity by domain before selecting a conflict strategy:

- **Immutable append-only events:** preserve valid events and deduplicate by stable event ID.
- **User-authored content:** preserve competing versions and request resolution unless a domain-specific merge is proven safe.
- **Independent fields:** field-level merge only where the entity contract explicitly defines compatible fields and invariants.
- **Scalar preferences:** last-write-wins only for explicitly designated low-risk fields with deterministic tie-breaking and visible provenance.
- **Personal memory, project context and shared user data:** apply the versioned operation/change protocol and entity-specific merge rules; do not overwrite a whole record merely because one client has a later timestamp.
- **Identity, credentials, permissions, device trust, entitlements, token ledger, audit events and task lifecycle:** no generic CRDT or last-write-wins. Use authoritative domain transitions and append-only audit/event history where applicable.
- **Deletion:** use durable tombstones for replicated Stage 1 entities, with authorization, retention and anti-resurrection rules in the owning entity contract. Alternative deletion markers do not replace the required tombstone semantics.

No universal conflict algorithm is approved. CRDT is deferred unless a later domain-specific review demonstrates a collaborative-editing need. Last-write-wins is never a universal fallback.

## 5. Offline and reconnect behavior

When Core Lite is unavailable, a client may continue permitted device-local work without server authority:

1. retain permitted UI/navigation state and read freshness-bounded cached Core Lite data;
2. use the owner-only local credential vault and local settings;
3. create/edit local notes, drafts and permitted local files;
4. execute typed personal-device capabilities only under local owner unlock and Android OS permissions;
5. run an already installed local model for explicitly local tasks when resource checks pass;
6. queue only Core-Lite-bound operations whose contracts define bounded durable storage, expiry, replay safety and authorization revalidation.

Core-Lite-owned tasks, policy decisions, model orchestration, owner/device administration, payments, entitlement changes and other authoritative operations remain pending or unavailable. The client must not report them as completed.

On reconnect:

1. authenticate and revalidate account, device and session;
2. exchange supported schema versions and the client's last durably committed cursor;
3. if the cursor is within the Core Lite retained range and the schema is compatible, request incremental change batches from that cursor; if the cursor is below the retained floor, invalidated, or cannot be reconciled because of a gap/incompatible schema, perform the atomic full resynchronization defined in Section 6;
4. durably apply each incremental batch before advancing its cursor, or commit the batch and cursor atomically; a full resynchronization replaces the cached authoritative snapshot and cursor atomically;
5. reconcile pending operations against the resulting authoritative entity versions and tombstones; reject or surface stale pre-deletion writes rather than replaying them as new live changes;
6. submit only still-valid pending operations with stable IDs and idempotency keys;
7. validate authorization and current domain policy at execution time;
8. deduplicate repeated delivery and detect gaps/incompatible versions;
9. commit accepted operations transactionally in Core Lite;
10. return durable acknowledgement and authoritative status;
11. advance client outbox state only after acknowledgement is verified.

A revoked device cannot submit new privileged changes. Unknown outcomes must be queried before retrying side effects. Do not use a client timestamp as proof that a change is newer or more authoritative.

## 6. Durable acknowledgement and outbox contract

Delivery may be at-least-once; processing of side effects must be idempotent.

- The sender retains an operation in its durable outbox until Core Lite acknowledges that specific operation after durable commit.
- A transport receipt or HTTP response before durable commit is not a commit acknowledgement.
- The Core Lite authenticates and authorizes the sender, validates schema/integrity/domain invariants, deduplicates by operation ID, commits the operation and required state, then returns the committed operation ID and authoritative result/status.
- If an acknowledgement is lost or the outcome is unknown, the sender must query authoritative operation status before retrying a side effect. If Core Lite confirms that the operation was not committed and the retry window remains valid, the sender may retry using the same idempotency key; Core Lite must not duplicate the side effect.
- The sender must not silently discard an operation already transmitted but not acknowledged.
- A Core Lite rejection is a durable terminal outcome, not a successful commit: Core Lite records the operation ID, terminal rejected status and a user-safe reason in durable operation-status storage, then returns that terminal outcome to the client. This terminal rejection closes delivery/retry for that operation but does not imply that its requested side effect occurred.
- After verifying a durable terminal rejection, the client moves the operation from the active retryable outbox into a separate durable, user-visible rejected/quarantine store. It releases active outbox capacity only after that local move is durably committed. Rejected operations remain visible and are never auto-deleted; the owner may explicitly discard them with confirmation or revise/resubmit as a new operation with a new ID and idempotency key. Quarantine capacity/retention must be bounded by a separately specified local policy; if quarantine storage is full, the client blocks new synchronization-dependent offline writes while preserving existing records.
- Cancellation after submission is a new authorized cancellation request; it is not local deletion of the submitted operation.
- Batch acknowledgements must identify each committed operation.
- Retry policy must be bounded, observable and safe; dead-letter/quarantine and reconciliation behavior must be defined in the API contract. Every operation has a finite, documented retry-validity horizon. Core Lite deduplication records for an idempotency key must remain available for at least the full accepted retry horizon. Content-bearing operation-log retention is a separate policy and must not make an expired operation executable again. Once an operation's retry horizon expires, Core Lite rejects it as expired without executing its side effect.

The owner-approved initial **1 MiB configurable outbox limit applies to Android only**. The Tauri Desktop shell submits local UI actions directly to Core Lite over loopback; it is not a second replicated client and has no separate sync outbox. Android warns the owner as its configured outbox approaches capacity. At capacity, it blocks only new changes that require synchronization; unrelated local functionality and explicitly device-local changes remain available. Existing queued operations are preserved and are never truncated or discarded to make room. The owner may increase the configured Android limit manually. The **90-day retry-validity horizon** is an operation/idempotency rule, not an assertion that the complete content-bearing journal is retained for 90 days. Core Lite's operation journal must reject or redact credentials, API keys and other secrets before durable persistence. Content-bearing journal retention is separate from idempotency retention: deletion of an entity must redact or remove its content-bearing payload from retained journal records while preserving only the minimum non-content audit metadata required by policy. Durable tombstones are mandatory and must remain until every still-relevant client cursor has advanced beyond the deletion; revoked or expired clients cease to be relevant after their Core Lite cursor lease is invalidated, at which point Core Lite may reclaim eligible tombstones. Until durable per-device cursor leases and acknowledgements exist, Core Lite conservatively retains tombstones without age-based deletion. When deletion redacts historical change payloads, the global retained floor advances beyond the deletion sequence so every pre-delete cursor is rejected with HTTP 410 and must obtain a full snapshot containing the tombstone. A client older than the retained cursor floor must be rejected from incremental replay and forced through a full resynchronization. Operation tombstones remain available for at least the complete 90-day operation/idempotency retry horizon; after that horizon the corresponding queued operation is expired and cannot be replayed. Expired tombstones may be reclaimed because full resynchronization is an atomic authoritative snapshot replacement: the client removes cached records absent from the snapshot and commits the replacement together with the new cursor, or uses an equivalent transactional mechanism that cannot retain stale deleted records. Exact cursor-floor calculation, client cursor lease duration, retry intervals and batch limits remain open contract details.

## 7. Client behavior and user-visible status

Clients must distinguish at least:
- local draft;
- queued for Core Lite;
- submitted / outcome pending;
- accepted or running;
- awaiting user confirmation;
- completed (Core Lite-confirmed);
- failed;
- cancelled;
- needs reconciliation;
- cached/stale data.

Use the exact state machine defined by the owning task/API contract; this list is a conceptual minimum, not a wire enum. Never display a Core operation as completed based only on local model output, a send attempt or a transport receipt.

Successful synchronization may be shown as ordinary status and does not require an owner notification. Synchronization errors, conflicts, expired credentials and unknown outcomes must be visible, actionable and trigger an owner notification. Do not expose sensitive queue payloads in notifications or logs.

## 8. Security invariants

1. Windows Core Lite owns authoritative Stage 1 shared state.
2. Client cache, drafts and outbox are not independent authorities.
3. Offline mode does not grant permissions or enable local authority failover.
4. Authentication and authorization are checked by Core Lite at execution time, not inferred from device IDs or UI state.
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
- permission changes between queueing and Core Lite execution;
- partial batch failure and durable per-operation acknowledgement;
- interrupted Android/Core Lite process and reconnect;
- backup restore followed by operation reconciliation without duplicate or lost authoritative state;
- offline Android cannot mutate Core-Lite-owned state or report Core Lite tasks as completed.

## 10. Decision gate

Before implementing synchronization for an entity, record:
- authoritative owner and permitted client operations;
- data classification, retention and deletion rules;
- schema/version and stable operation identity;
- idempotency and durable acknowledgement semantics;
- conflict/merge or append-only transition rules;
- the exact per-client offline-write catalogue (until each owning domain contract explicitly lists permitted offline operations, no Core-Lite-dependent operation may be queued); Android's settled 1 MiB outbox limit and queue-full behavior are defined in Section 6; Desktop-shell mutations use the local Core Lite API and do not require a second sync outbox;
- executable protocol vectors and failure tests.

A CRDT requires a separate domain-specific decision. Security/economic domains require explicit authoritative state transitions. Do not select a database or transport as a substitute for defining semantics.

## 11. Superseded legacy assumptions

The following earlier server-hosted Stage 1 assumptions are superseded by owner-accepted ADR-0010–ADR-0016. This document defines Stage 1 Android ↔ Windows Core Lite synchronization. Stage 2 server-hosted Mother Core/PostgreSQL is a migration target, not a Stage 1 prerequisite. Implementers must use the Core Lite authority model for Stage 1.

- a server-hosted Mother Core/PostgreSQL being required for Stage 1;
- Android or the Tauri Desktop renderer acting as an independent shared-data authority;
- the Desktop shell directly owning the shared operation journal or SQLite database;
- timestamp-based conflict resolution or automatic authority failover;
- treating Stage 2 central Mother Core as a prerequisite for proving Android ↔ Windows integration.

Earlier two-local-Core designs are superseded where they conflict with ADR-0010–ADR-0016. No legacy rule may override Core Lite's Stage 1 authority or domain-specific contracts.

## 12. Open contract details

The following remain to be specified before implementation relies on them. The mandatory behavior already stated in Sections 5–7 is settled and must not be treated as undecided:
- exact API/Bridge operation envelope and event protocol;
- endpoint paths, authentication and authorization scopes;
- per-entity authority catalogue and conflict rules;
- cursor, ordering, idempotency and durable acknowledgement format;
- Desktop-shell mutations are local Core Lite API calls, not a second replicated outbox; Android's 1 MiB limit and queue-full behavior are settled in Section 6;
- cache freshness/retention and local draft policy;
- schema compatibility and migration;
- exact retained cursor-floor calculation, client cursor lease/inactivity expiry and tombstone reclamation timing; mandatory tombstones, stale-client rejection and atomic full-resync behavior are defined in Section 6;
- backup/restore interaction and disaster recovery.

The Bridge workstream README is a workstream summary and does not override ADR-0010–ADR-0016 or this detailed Stage 1 synchronization semantics document.

This document records synchronization semantics and does not claim that the protocol or implementation exists.

## Follow-up protocol decision work

The remaining Core Lite change-feed, cursor-floor, client-lease, tombstone-reclamation and atomic-snapshot wire-contract decisions are tracked separately in [Issue #279](https://github.com/micronizationlab/glafira-open-source/issues/279). That issue is design-only: it must not be treated as an approved endpoint, retention policy, permission change or implementation authorization. Issue #274 must not invent these details while implementing the already-approved operation submission and durable-receipt path.
