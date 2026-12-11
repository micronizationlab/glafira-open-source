# Core Lite Sync Pull Protocol — Decision Proposal

- **Status:** Proposal only; no owner-approved wire contract or retention values.
- **Issue:** #279
- **Baseline:** Stage 1 Windows Core Lite + SQLite; Android is an authenticated client.
- **Normative decisions:** ADR-0010–ADR-0013, especially ADR-0012 and ADR-0013.
- **Related:** `docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md`, #274, #277.

## 1. Purpose and non-goals

This proposal identifies the missing server-to-client pull protocol required for Android reconnect reconciliation. It does not authorize implementation, API/schema changes, permission changes, or retention-policy changes. It does not change the approved 90-day operation/idempotency horizon or the Android 1 MiB outbox limit.

The Stage 1 authority remains Core Lite. Android cache, cursor and outbox never become shared-data authority. Stage 2 must be able to replace SQLite persistence and local identity adapters without changing domain-level sync semantics.

## 2. Verified implementation baseline

The current `main` tree establishes the following facts:

- `OperationJournal` stores operation receipts in SQLite. Applied domain effects and their durable operation receipt are committed in one write transaction.
- The journal has a 90-day idempotency horizon and durable operation identity, payload fingerprint, device/session attribution, terminal status and failure code.
- Deletion operations create durable `operation_tombstones`; stale writes against tombstoned aggregates are rejected.
- The existing operation API supports authenticated POST submission and per-operation receipt lookup. Receipt lookup is restricted to the originating device.
- The current journal does **not** expose a global monotonic change cursor, ordered change-feed, cursor lease registry, retained cursor floor, or authoritative full-snapshot endpoint.
- Android's local `OutboxStore` already has transactional cursor metadata, incremental-batch application and atomic full-snapshot replacement primitives. These local primitives do not imply a compatible Core pull API exists.

Therefore, the server cannot safely implement incremental replay merely by exposing current operation-log rows: the operation log is an idempotency/receipt journal, not yet a complete ordered domain-change feed. Its content/receipt retention is separate from tombstone and replication retention.

## 3. Required invariants

Any selected protocol must preserve all of these:

1. A cursor represents a durable, authoritative position in the shared-data change stream, not a client timestamp or device-local sequence.
2. A cursor must never advance past a committed domain change that the client has not been given or otherwise safely accounted for.
3. Domain mutation, durable change-feed record and operation receipt must become visible atomically.
4. Delivery may repeat; clients deduplicate by stable change identity and apply changes idempotently.
5. Deletion tombstones dominate stale entity snapshots and remain available while any valid client cursor may still need them.
6. A revoked device cannot keep a cursor lease alive or access a change feed using an expired/revoked session.
7. A cursor below the retained floor, with a gap, unknown format or invalidated lease must be rejected into full resynchronization; the server must not silently skip history.
8. A full snapshot represents one consistent authoritative point. The client replaces entities, tombstones and cursor atomically.
9. Payloads expose only allowlisted shared project/task fields. No credentials, private notes, secrets or unrelated owner data are included.
10. No API response, local cache or transport receipt may be presented as a completed user operation without the durable Core receipt.

## 4. Change-feed storage alternatives

### Option A — append-only change journal with server-assigned sequence

Add a dedicated change record in the same SQLite transaction as each shared-domain mutation and operation receipt. A candidate record would include a monotonic sequence, stable change ID, domain, aggregate ID, entity version, change kind, originating operation ID and a bounded allowlisted snapshot/reference.

- Advantages: sequence order is assigned by Core; cursor can be advanced over a well-defined stream; portable to PostgreSQL.
- Risks: requires every mutation path to append exactly one appropriate change record; payload retention and privacy redaction must be designed separately from operation receipt retention.
- Required proof: transaction tests showing no domain write without its change record and no change record without its domain write.

### Option B — derive feed from the current operation journal

Read applied operation records and infer entity changes from them.

- Advantages: fewer new tables and some existing operation identity/ordering data.
- Risks: current operation records have no global commit sequence; idempotency cleanup purges terminal records after the 90-day horizon; not every future shared-domain mutation is guaranteed to originate as an Android operation. This is not sufficient as-is for durable replication.
- Viable only if the journal is extended with durable commit ordering and a retention model independent of the 90-day receipt horizon.

### Option C — domain-specific change tables

Each shared domain maintains its own ordered change stream and exposes a common adapter.

- Advantages: explicit domain semantics and independent evolution.
- Risks: multiple sequence spaces complicate one client cursor; cross-domain atomic snapshots and ordering become more difficult; increases implementation and migration complexity.

**Open owner decision:** select a single global stream or a domain-partitioned cursor model. Do not assume Option A is approved merely because it appears simplest.

## 5. Cursor and pagination alternatives

A cursor should be opaque to clients or a strictly validated non-negative sequence, monotonically increasing and scoped to the owner/authorized device context.

Candidate request/response semantics (illustrative, not an approved endpoint or schema):

- request: last durably applied cursor and bounded page size;
- response: ordered change entries, cursor through which the server has scanned, next-page indication, and explicit reset-required outcome;
- client commits each page's entities/tombstones and its corresponding cursor in one local SQLite transaction.

A page must distinguish the last returned change from the highest stream position scanned. If records are filtered by authorization or domain visibility, the client still needs an explicit safe cursor boundary; it must never infer one from the final returned item.

Alternatives:
- **Sequence cursor:** simple and efficient, but exposes stream cardinality and needs retention-floor handling.
- **Opaque signed cursor:** hides storage representation and can bind owner/schema/filter context, but adds key rotation and token lifecycle complexity.
- **Partitioned cursor map:** supports independent domains, but makes atomic multi-domain snapshot and merge semantics harder.

**Open owner decisions:** cursor representation, page size/byte bounds, filter semantics, schema compatibility behavior and whether cursors are owner-wide or device-specific.

## 6. Cursor lease and tombstone reclamation

ADR-0012 requires tombstones to remain until relevant cursors advance or are invalidated by retention policy. The system therefore needs a precise definition of a relevant client.

Alternatives:

1. **No automatic lease expiry:** safest for indefinitely offline devices, but tombstones may accumulate without bound.
2. **Time-bounded device cursor lease:** bounds retention; after expiry the device must perform a full snapshot. Requires owner-approved duration, refresh semantics, and behavior during prolonged offline use.
3. **Owner-controlled device retention:** explicit device revocation/removal invalidates its cursor; inactive devices remain relevant until the owner removes them. Predictable but operationally burdensome.
4. **Hybrid lease plus explicit revocation:** lease expiry bounds inactive devices; revocation invalidates immediately; both force full resync on reconnect.

A lease must be tied to a trusted device identity, not merely a bearer token or network address. Only a currently valid session with the appropriate owner-approved read/cursor permission may advance it. A revoked or expired device cannot refresh its lease.

Tombstone reclamation is safe only after every still-relevant cursor has advanced beyond the tombstone or its lease has been authoritatively invalidated. A client older than the retained floor must receive an explicit reset-required result and full snapshot; it must not receive a partial feed that resurrects deleted data.

**Open owner decisions:** lease duration, renewal trigger, inactivity definition, grace period, explicit device-removal semantics, and tombstone safety margin.

## 7. Atomic full-snapshot alternatives

A full snapshot must bind all returned entity records, tombstones and its cursor to the same consistent Core database state.

- **Single bounded response:** simplest atomicity; only suitable if the entire allowlisted project/task snapshot can be proven to fit strict response limits.
- **Paged snapshot with server-side snapshot ID:** supports larger datasets; requires a stable snapshot representation, expiry, cleanup and binding to the requesting device/session.
- **Materialized versioned snapshot:** explicit consistency and resumability; adds storage, lifecycle and invalidation complexity.

A cursor returned with page one while later pages read live mutable tables is not a consistent snapshot. A snapshot token must not silently outlive its retention/authorization window. Revocation during snapshot transfer must stop further pages; the Android client must not publish a partially downloaded snapshot as current.

Android already has a local transaction boundary capable of replacing cached entities/tombstones and the cursor together. Server-side snapshot consistency and client-side local atomicity are separate requirements; both need tests.

**Open owner decisions:** selected snapshot strategy, maximum entity count/bytes, token expiry and behavior when authorization changes mid-transfer.

## 8. Candidate API surface (illustrative only)

The following logical operations are needed; paths, verbs, schemas and permission names are deliberately not selected here:

- read current sync capabilities and supported schema versions;
- read a bounded ordered change page after a cursor;
- acquire/refresh a device cursor lease;
- request a full snapshot and receive a snapshot identity/cursor;
- read bounded snapshot pages if the selected snapshot strategy is paginated;
- receive an explicit reset-required / cursor-expired / schema-incompatible outcome.

Do not add a generic database export endpoint. Do not expose shell, file-system or SQLite access. Each operation requires a typed allowlist, current device session, current authorization and no-store responses.

## 9. Failure and security scenarios

Acceptance tests must cover:

- a Core commit followed by a lost response, then same-cursor retry without duplicate effects;
- a page with repeated changes and out-of-order network delivery;
- cursor gap, cursor below retained floor and unknown cursor format;
- a deletion followed by an older cached entity update;
- tombstone reclamation only after all relevant leases advance or are invalidated;
- revoked device attempting feed read, lease refresh and snapshot continuation;
- session expiry or permission revocation between pages;
- interrupted snapshot download and app process death before local commit;
- crash before/after atomic server mutation + feed record + receipt commit;
- schema mismatch and migration between supported client versions;
- oversized page/snapshot, malformed identifiers and bounded resource exhaustion;
- secret/private-note exclusion from all change payloads, errors, diagnostics and logs.

Error responses must be bounded and user-safe; they must not reveal whether another device or owner record exists.

## 10. Stage 2 migration

Keep the protocol independent of SQLite row IDs, SQLite-specific query syntax and local process assumptions. Stage 2 may move the authoritative journal/change stream and lease registry to PostgreSQL, but must preserve the externally accepted cursor semantics, stable change IDs, transaction boundaries, tombstone rules and full-snapshot consistency. Redis/Valkey may not become the durable cursor or change-log source of truth.

## 11. Owner decision checklist

No option below is accepted by this proposal. Record explicit owner decisions before turning the proposal into API schemas or implementation:

- [ ] Global change sequence vs domain-partitioned cursors.
- [ ] Sequence vs opaque cursor representation.
- [ ] Device-specific vs owner-wide cursor.
- [ ] Cursor lease expiry and renewal semantics.
- [ ] Tombstone reclamation rule and safety margin.
- [ ] Single-response vs paged/materialized full snapshot.
- [ ] Snapshot token expiry and revocation behavior.
- [ ] Exact endpoint shapes, read scopes and schema-version policy.
- [ ] Page/response size limits and resource budgets.

## 12. References

- [ADR-0010 — Stage 1 authority model](adr/adr-0010-stage1-authority-model.md)
- [ADR-0011 — Core Lite profile](adr/adr-0011-core-lite-profile.md)
- [ADR-0012 — Offline synchronization protocol](adr/adr-0012-offline-sync-protocol.md)
- [ADR-0013 — Device pairing and session model](adr/adr-0013-device-pairing-and-session-model.md)
- [Stage 1 synchronization semantics](LOCAL_FIRST_SYNC_SEMANTICS.md)
- [Issue #274 — Android delivery and durable ACK lifecycle](https://github.com/micronizationlab/glafira-open-source/issues/274)
- [Issue #277 — synchronization topology reconciliation](https://github.com/micronizationlab/glafira-open-source/issues/277)
