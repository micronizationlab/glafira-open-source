# Local-First Synchronization Semantics

**Status:** contract proposal with owner-approved current two-app synchronization policy. The current Android + Mother Desktop rules in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md) are normative for this test configuration; this document supplies protocol details that do not conflict with that ADR.
**Owners:** WS07 sync protocol, WS03 domain semantics, WS08 persistence and backup.

> **Current test topology:** GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop. Each has its own local core and SQLite. Bridge connects the two over the selected REST + WebSocket mechanisms. No third GLAFIRA Server application is part of this test setup. Server-side variants below are future/optional architecture only.
**Owners:** WS07 sync protocol, WS03 domain semantics, WS08 persistence and backup.

## 1. Separate three concerns

- WS03 defines what a memory/knowledge record means, its ownership, classification, provenance, retention and deletion.
- WS07 defines replication identity, change delivery, cursors, ordering metadata, reconnect and conflict exchange.
- WS08 persists authoritative local state, migrations, backup/restore and integrity. Backup is not synchronization.

## 2. Minimum change envelope

Each replicated change needs a stable change ID, entity/type ID, logical owner/scope, schema version, origin device ID, per-origin sequence or equivalent causal metadata, creation time (informational, not sole ordering authority), operation type, payload/reference, tombstone marker where applicable, and integrity/authentication metadata. Receivers must be idempotent and reject unauthorized scope or incompatible schema.

Wall-clock timestamps alone are insufficient to establish causal order. Device clocks may drift or be incorrect.

## 3. Conflict classes

The rules below are the generic design taxonomy for future/multi-domain profiles. For the current Android + Mother Desktop test pair, the owner-approved rule in ADR-0005 takes precedence: Mother Desktop wins conflicts for all records explicitly designated as shared/synchronized, regardless of timestamps; Android-only local data is outside that rule. Domain-specific authorization and invariants still prohibit treating credentials, permissions, financial postings or privileged task transitions as ordinary content overwrites.

Classify conflicts by domain before selecting an algorithm:
- immutable append-only events: preserve both; deduplicate by stable event ID;
- independent fields with explicit merge semantics: field-level merge may be safe;
- user-authored text/content: preserve competing versions and request user resolution unless a domain-specific merge is proven safe;
- settings/preferences: last-write-wins may be acceptable only for explicitly designated scalar fields with deterministic tie-breaking and visible provenance;
- counters/sets: consider CRDT only where operations and invariants have a proven merge model;
- security, identity, permissions, key state, financial ledger and task lifecycle: never use generic last-write-wins; enforce the authoritative owner and domain-specific transition rules;
- deletion/tombstones: propagate deletion intent and retention metadata; define resurrection prevention and legal/owner-approved retention behavior.

No single conflict algorithm is appropriate for all entities. CRDT is not a default architecture, and last-write-wins is not a universal fallback.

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

Before implementing multi-device sync, inventory replicated entity types and their invariants, choose conflict behavior per type, document owner authority and create executable test vectors. Then compare operation-log, field-merge and CRDT approaches against those vectors. Do not select a database or transport as a substitute for defining semantics.

## 7. Owner-approved Android + Mother Desktop synchronization boundary

For the current test pair, **GLAFIRA Mother Desktop is the authoritative source for shared synchronized data**. This is the owner's explicit decision and supersedes any generic server-authority wording in older proposals for this test profile.

- Android and Mother Desktop each retain their own local SQLite database and local runtime/core.
- Android remains locally usable while the laptop is off. It persists eligible outbound changes in its local Bridge Outbox.
- On reconnection, Bridge automatically resumes delivery and reconciliation.
- For a shared record changed on both devices, the Mother Desktop version wins regardless of timestamps. The conflicting Android version is replaced during reconciliation.
- Android-only records that are not in the shared-data catalogue remain local and are not overwritten by Mother Desktop.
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
