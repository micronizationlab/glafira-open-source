# Local-First Synchronization Semantics

**Status:** contract proposal with owner-approved current two-app synchronization policy. The current Android + Mother Desktop topology, queue and retention rules in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md) remain normative; conflict and domain-authority semantics are refined by [ADR-0007](adr/0007-core-server-bridge-security-release-decisions.md). This document supplies protocol details consistent with both.
> **Current test topology:** GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop. Each has its own local core and SQLite. Bridge connects the two over the selected REST + WebSocket mechanisms. No third GLAFIRA Server application is part of this test setup. Server-side variants below are future/optional architecture only.

## 1. Separate three concerns

- WS03 defines what a memory/knowledge record means, its ownership, classification, provenance, retention and deletion.
- WS07 defines replication identity, change delivery, cursors, ordering metadata, reconnect and conflict exchange.
- WS08 persists authoritative local state, migrations, backup/restore and integrity. Backup is not synchronization.

## 2. Minimum change envelope

Each replicated change needs a stable change ID, entity/type ID, logical owner/scope, schema version, origin device ID, per-origin sequence or equivalent causal metadata, creation time (informational, not sole ordering authority), operation type, payload/reference, tombstone marker where applicable, and integrity/authentication metadata. Receivers must be idempotent and reject unauthorized scope or incompatible schema.

Wall-clock timestamps alone are insufficient to establish causal order. Device clocks may drift or be incorrect.

## 3. Conflict classes

The rules below are the generic design taxonomy for future/multi-domain profiles. For the current Android + Mother Desktop test pair, ADR-0005 remains normative for topology, queue, journal, retention and reconnect behavior. ADR-0007 refines conflict semantics: approved user-owned data classes use the versioned Operation Log + tombstones for MVP; CRDT is deferred pending a domain-specific review; Mother Desktop coordinates the current exchange but must not discard valid concurrent operations through whole-record last-write-wins. Android-only local data remains local. Security/economic domains remain outside generic client conflict resolution.

Classify conflicts by domain before selecting an algorithm:
- immutable append-only events: preserve both; deduplicate by stable event ID;
- independent fields with explicit merge semantics: field-level merge may be safe;
- user-authored text/content: preserve competing versions and request user resolution unless a domain-specific merge is proven safe;
- settings/preferences: last-write-wins may be acceptable only for explicitly designated scalar fields with deterministic tie-breaking and visible provenance;
- owner-controlled user data, personal memory, settings and project context: use the versioned Operation Log + tombstones for MVP, with domain-specific merge rules; evaluate CRDT later only for a proven collaborative-editing need;
- security, identity, credentials, permissions, key state, token ledger, VPN entitlement, device trust, audit events and task lifecycle: do not use CRDT or generic last-write-wins; enforce authoritative domain transitions and append-only audit/event history where applicable;
- deletion/tombstones: propagate deletion intent and retention metadata; define resurrection prevention and legal/owner-approved retention behavior.

No single conflict algorithm is appropriate for all entities. The owner-selected MVP protocol is a versioned Operation Log + tombstones; CRDT is deferred for later domain-specific evaluation and is never authority for security/economic state. Last-write-wins is not a universal fallback.

## 4. Offline and reconnect

A disconnected device may create local pending changes within its authority. On reconnect:
1. authenticate device and verify current authorization/revocation state;
2. exchange cursors and supported schema versions;
3. transfer changes idempotently with bounded batches;
4. detect gaps, duplicates, stale epochs and incompatible versions;
5. classify conflicts by domain policy;
6. apply safe deterministic merges or surface unresolved conflicts;
7. persist an auditable reconciliation result and advance cursor only after durable commit.

A retry after timeout must query the change/task idempotency key before reapplying a side effect. Revoked devices cannot submit new privileged changes. iOS background execution is opportunistic; sync must resume safely when the app next runs.

## Durable ACK and outbox commit contract

Delivery is at-least-once; processing is idempotent. The sender retains an operation in its durable outbox until the receiver returns an ACK for that specific event (or lists its event ID in a batch ACK) **after durable commit**. A transport receipt is not sufficient.

Before ACK, the receiver authenticates and authorizes the sender, validates schema/signature/integrity and domain invariants, deduplicates by event_id, transactionally commits the event and required state, then returns the committed event ID and optional cursor/resolved state. If ACK is lost or the outcome is unknown, the sender retries the same event ID; the receiver deduplicates it. The sender must not silently discard an event already transmitted but not acknowledged. Cancellation after transmission requires an authorized cancel/tombstone operation; cancellation before first transmission may remove the local pending operation when domain rules permit.

The outbox uses bounded exponential backoff with jitter, retry budget/attempt cap, dead-letter/quarantine state, visible pending/retrying/failed/synced status and reconciliation by cursor/watermark/event hashes. Batch acknowledgements identify each committed event. Preserve ADR-0005 queue capacity and retention behavior; no unrelated local functionality is blocked by sync queue pressure.

## 5. Acceptance tests

- duplicate, reordered, delayed and missing change delivery;
- concurrent edits on two offline devices;
- clock skew and device restart/sequence reset;
- tombstone propagation and stale-device resurrection attempt;
- schema-version mismatch and migration;
- device revocation during offline period;
- partial batch failure and retry after unknown outcome;
- permission changes while disconnected;
- conflict cases for every replicated entity class;
- backup restore followed by sync without duplicate or lost changes.

## 6. Decision gate

Before implementing each replicated entity, inventory its invariants, select and document the operation envelope, authority, idempotency and domain-specific merge/append rules, then create executable protocol/test vectors. A CRDT requires a separate later decision. For security/economic domains, specify authoritative state transitions and append-only event handling instead. Do not select a database or transport as a substitute for defining semantics.

## 7. Owner-approved Android + Mother Desktop synchronization boundary

For the current test pair, **GLAFIRA Mother Desktop is the coordination and authoritative local endpoint** for the shared-data profile, subject to the versioned operation-log protocol and entity-specific rules in ADR-0007/0009. This does not make it a third server or authorize it to overwrite Android-only data or security/economic domains.

- Android and Mother Desktop each retain their own local SQLite database and local runtime/core.
- Android remains locally usable while the laptop is off. It persists eligible outbound changes in its local Bridge Outbox.
- On reconnection, Bridge automatically resumes delivery and reconciliation.
- Approved user-owned data/memory/settings/project-context records replicate through the versioned operation log; only explicitly tested domain merge rules may combine them; a concurrent Android operation must not be discarded solely because Mother Desktop also changed the record.
- Security/economic and other authoritative shared records use their explicit domain authority and transition rules; they must not inherit a generic whole-record last-write-wins rule.
- Android-only records outside the shared-data catalogue remain local.
- The initial Android outbound queue limit is 1 MiB and is owner-adjustable. Warn as the limit approaches. At capacity, block only new changes that require synchronization; preserve queued changes and unrelated local work.
- Full synchronization history is stored only on Mother Desktop for 90 days, then deleted without archive. Android keeps only the operational queue/retry/acknowledgement state.
- Notify only on synchronization errors and conflicts. Successful sync is shown as ordinary UI status. Queue size/capacity is shown only on Mother Desktop.
- Synchronization is automatic; there is no manual “Synchronize now” command.

The exact shared-data catalogue, per-entity authorization, event envelope, idempotency keys, acknowledgement protocol, schema compatibility, tombstones and atomic reconciliation algorithm still require implementation specifications and executable tests. The owner's authority decision does not justify applying Mother Desktop overwrite semantics to Android-only data, financial ledger, security credentials, identity or permissions without their own domain authorization rules.

### Future server and additional-device profiles

A separately deployed Mother server may be considered in a future architecture decision. If introduced, its authority, data ownership and deployment topology must be explicitly approved; it must not be silently substituted for Mother Desktop in the current test profile. Additional devices/platforms likewise require an explicit extension of the shared-data catalogue and authority model.

### File transfer boundary

Cross-device file transfer is separate from memory synchronization. Do not infer automatic bidirectional file-byte replication from the memory change feed. A file may be referenced by a memory record without making its bytes part of automatic memory replication. Transfer behavior must be specified separately.

Offline operation does not grant new network permissions, agent capabilities, high-impact approvals or assignments.


## 8. Owner-approved entity conflict policy (ADR-0006)

| Data class | Synchronization/conflict model | Authority boundary |
|---|---|---|
| Owner data, personal memory, settings, project context | Versioned operation log + tombstones; domain-specific merge rules; CRDT deferred pending review | Mother Desktop coordinates current two-app exchange; Android-only data remains local |
| Token ledger and economic postings | No CRDT/LWW; append-only idempotent postings and compensating events | Authoritative Core/domain service when deployed; not writable by clients |
| VPN entitlements, device trust, identity, credentials, permissions | No CRDT/LWW; explicit authorized state transitions with audit | Authoritative Core/domain service when deployed |
| Audit events | Append-only, idempotent event history; no overwrite merge | Owning security/domain service |
| Task lifecycle and privileged assignments | Durable state machine and authorized transitions; no generic LWW | Task/Core authority |

The current Android + Mother Desktop test pair has no third separately deployed server. Where a security/economic domain is not deployed, do not simulate server authority by allowing Android to mutate it; expose the capability as unavailable or use only the explicitly assigned local Mother core boundary. A future server Core requires a separate deployment decision.



