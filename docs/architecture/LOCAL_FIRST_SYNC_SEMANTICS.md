# Local-First Synchronization Semantics

**Status:** contract proposal; conflict algorithm and transport remain unselected.
**Owners:** WS07 sync protocol, WS03 domain semantics, WS08 persistence and backup.

## 1. Separate three concerns

- WS03 defines what a memory/knowledge record means, its ownership, classification, provenance, retention and deletion.
- WS07 defines replication identity, change delivery, cursors, ordering metadata, reconnect and conflict exchange.
- WS08 persists authoritative local state, migrations, backup/restore and integrity. Backup is not synchronization.

## 2. Minimum change envelope

Each replicated change needs a stable change ID, entity/type ID, logical owner/scope, schema version, origin device ID, per-origin sequence or equivalent causal metadata, creation time (informational, not sole ordering authority), operation type, payload/reference, tombstone marker where applicable, and integrity/authentication metadata. Receivers must be idempotent and reject unauthorized scope or incompatible schema.

Wall-clock timestamps alone are insufficient to establish causal order. Device clocks may drift or be incorrect.

## 3. Conflict classes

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

## 7. Owner-approved Mother memory and file-transfer boundary

The server-side GLAFIRA Mother memory is the authoritative source of truth for shared RRS memory. Mobile, Desktop and other authorized devices may keep bounded local caches and create offline changes within their local authority. On reconnect, devices authenticate and reconcile queued memory changes with the server using the domain-specific conflict classes above. The system preserves provenance, competing versions and decision history; it must not silently overwrite material decisions or use generic last-write-wins for identity, permissions, financial state or task lifecycle.

Cross-device file transfer is a separate capability from memory synchronization. Files between the Mother server, Windows, Android and iOS are transferred manually on an explicit request; do not infer automatic bidirectional file synchronization from the memory change feed. A file may be referenced by a memory record without making its bytes part of automatic memory replication.

Offline operation does not grant new network permissions, agent capabilities, high-impact approvals or assignments. Locally queued changes remain pending until authenticated reconciliation succeeds. Revoked or stale devices cannot use offline state to override server authority.
