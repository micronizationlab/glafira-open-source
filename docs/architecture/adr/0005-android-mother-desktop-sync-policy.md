# ADR-0005: Android–Mother Desktop test topology and synchronization policy


## Owner-approved topology supersession — 2026-12-05

This section supersedes the conflicting application/runtime topology in this ADR and in any earlier description of the Stage 1 test pair:

- Stage 1 has exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**.
- **GLAFIRA Mother main Core is hosted on the server**, together with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces.
- GLAFIRA Server Desktop is a full desktop client with all ordinary Desktop functionality plus server-administration modules. Ordinary GLAFIRA Desktop is a later build/profile derived from the same modular codebase with server-administration modules excluded.
- There is no Stage 1 local Mother Core sidecar inside the Desktop client and no separate third Server client application.

The historical local-core topology, independent Android/Mother local-core authority, laptop-offline behavior and synchronization rules that depend on a local Mother Desktop endpoint are **not active implementation requirements** unless separately revalidated against the server-hosted Mother architecture. In particular, do not carry forward the old queue/journal/retention authority as a server contract by implication. A dedicated server-authoritative Bridge/synchronization design must define ownership, offline queueing, acknowledgements, conflict handling and retention before implementation.

This supersession changes architecture direction only. It does not assert that server hosting, authentication, Bridge, models, storage or either application is implemented.

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Related decisions:** ADR-0001, ADR-0002, ADR-0003; owner decisions 20–32
- **Scope:** Current GLAFIRA Open Source Android + GLAFIRA Mother Desktop integration-test configuration
- **Refinement:** ADR-0007 supersedes section 2 below on conflict authority; all other topology, queue, journal and retention decisions remain in force unless separately refined.

## Context

The owner clarified that the current integration-test setup consists of two applications: **GLAFIRA Android** on the phone and **GLAFIRA Mother Desktop** on the Windows laptop. They communicate through Bridge. The current setup does not include a third, separately deployed GLAFIRA Server application.

Each application has its own local runtime/core and SQLite database. Mother Desktop has a small local Mother core as part of the desktop application. This ADR records the owner's synchronization and offline-operation choices for this two-application test configuration. It does not create a separate server product or silently redefine future production/network services.

## Decision

### 1. Current application topology and offline operation — owner decision 20

- The current test pair is **GLAFIRA Android** and **GLAFIRA Mother Desktop**.
- Android runs on the phone; Mother Desktop runs on the Windows laptop.
- The applications communicate through the separate **Bridge** transport layer, using the already selected **REST + WebSocket** communication approach.
- There is **no third, separately deployed GLAFIRA Server application** in this current test configuration.
- Mother Desktop contains its own small local Mother core; Android contains its own mobile core.
- Each device keeps its own local SQLite database.
- If the laptop/Mother Desktop is shut down or unreachable, Android continues operating using its own core, local data and whatever local AI capabilities/models are actually available on the phone.
- When connectivity returns, Bridge automatically resumes synchronization.
- This decision does not claim that every AI feature is available offline: capabilities requiring a model or service that is not present locally remain unavailable until that dependency is available.

### 2. Conflict authority — historical decision, refined by ADR-0007

The original Mother-wins rule below is superseded by [ADR-0007 decisions 4 and 7](0007-core-server-bridge-security-release-decisions.md). For shared user-owned records, apply valid CRDT merge semantics first; then use domain-specific conflict policy. Mother Desktop is the current local coordination endpoint, but it must not silently replace concurrent Android changes. Security/economic domains use their designated authoritative Core/domain service and are excluded from generic client-side merge.

The original owner answer is retained here only as decision history, not as the active conflict algorithm.

### 3. Offline change queue — owner decisions 22, 27–29

- While Mother Desktop is unavailable, Android persists eligible outbound changes locally in its SQLite-backed Bridge Outbox/queue.
- The queue is retained until connectivity returns and synchronization/reconciliation can proceed; it must not silently discard pending changes.
- The initial maximum queue size is **1 MiB**.
- The owner may manually increase the configured queue limit in GLAFIRA settings.
- The application warns the owner as the queue approaches its configured limit.
- When the queue reaches its limit, Android blocks **new changes that require synchronization** until capacity is available. It must not block unrelated local functionality or changes that are explicitly device-local.
- Existing queued changes remain preserved.
- After reconnection, queued changes are delivered automatically and conflicts are resolved using the Mother Desktop authority rule in section 2.

The 1 MiB value is the initial configurable operational limit, not permission to truncate, overwrite or delete queued records.

### 4. Synchronization journal and retention — owner decisions 23–25

- The full synchronization history is stored **only on GLAFIRA Mother Desktop**.
- The journal records synchronization changes/events, timestamps, outcomes and conflicts, with enough diagnostic context to investigate failures.
- Android retains only the minimal technical state required for reliable queue/outbox operation, retries and delivery acknowledgements; it does not maintain a second full synchronization history.
- Mother Desktop retains synchronization history for **90 days**.
- Entries older than 90 days are automatically deleted **without archival**.

### 5. Notifications and status visibility — owner decisions 26 and 31

- Notify the owner about synchronization **errors and conflicts**.
- Do not send a notification for every successful synchronization.
- Successful synchronization is represented by the ordinary status in the interface.
- Queue size and remaining configured capacity are displayed **only in GLAFIRA Mother Desktop**, not in the Android UI.

### 6. Synchronization trigger — owner decision 32

Synchronization is automatic. There is no owner-facing manual “Synchronize now” command in this configuration.

Automatic synchronization must resume after connectivity is restored and must safely retry pending work without duplicating committed changes.

## Existing implementation boundaries

This ADR reuses the already selected architecture rather than introducing parallel infrastructure:

- Bridge remains the separate transport layer.
- REST + WebSocket remain the selected communication mechanisms.
- SQLite remains the local store on each device.
- Existing Bridge Outbox/Inbox and delivery/retry mechanisms should be reused; do not introduce a second global task queue solely for synchronization.
- Mother Desktop's local core and Android's mobile core remain distinct local execution boundaries.

The exact shared-data catalogue, record identifiers, schema/version compatibility, deletion/tombstone semantics, idempotency keys, acknowledgement protocol, retry/backoff parameters, queue accounting method and transactional reconciliation algorithm still require implementation-level specifications and tests. This ADR does not invent those details.

## Security, data integrity and failure handling

- Local-LAN reachability is not authentication or authorization.
- Bridge requests must use the accepted device authentication and Core authorization boundaries.
- Pending queue entries must survive app restarts and temporary network loss.
- Delivery must be idempotent or reconciled by stable operation identifiers so retries do not apply a mutation twice.
- A successful transport send is not equivalent to a committed synchronization; the sender must retain pending work until the defined acknowledgement is received.
- Conflict reconciliation must be atomic per record/operation where supported. If Mother Desktop cannot provide an authoritative response, Android must retain the pending item and retry rather than guess.
- Queue-full handling must preserve already queued work and clearly report why synchronization-dependent changes are temporarily blocked.
- The synchronization journal must not include credentials, API keys or other secrets.

## Consequences

### Positive
- Android remains useful when the laptop is off or disconnected.
- The current test setup remains a clear two-application system without an accidental third server product.
- Shared-data conflict resolution is deterministic.
- Offline changes are retained for later reconciliation.
- The owner can monitor queue pressure centrally from Mother Desktop.

### Trade-offs
- Mother Desktop availability is required to resolve conflicts in shared data.
- Android may temporarily block new synchronization-dependent changes when its configured queue limit is reached.
- A 90-day, non-archived journal limits long-term forensic history.
- The queue limit and its accounting unit need precise implementation and test coverage.

## Acceptance criteria

- A test run can operate with only GLAFIRA Android and GLAFIRA Mother Desktop; no third GLAFIRA Server application is required.
- Android continues local operation with the laptop powered off.
- Reconnection triggers automatic synchronization without a manual command.
- A shared-record conflict resolves in favor of Mother Desktop even when the Android edit has a later timestamp.
- Android-only records outside the shared-data catalogue remain local.
- Pending outbound changes survive process restart and network loss.
- The initial queue limit is 1 MiB and can be increased by the owner.
- Approaching/full queue conditions produce the specified warning/blocking behavior without deleting queued work or disabling unrelated local functions.
- Full synchronization history exists only on Mother Desktop, is retained for 90 days and is deleted without archive after expiry.
- Only synchronization errors and conflicts trigger owner notifications.
- Queue size and remaining capacity are visible only in Mother Desktop.
- All success/failure claims are backed by tests; this ADR itself does not assert that implementation is complete.

## Approval

- **Owner decisions recorded:** 20–32.
- **Decision date:** 2026-12-04.
- **Status:** Accepted as the owner-approved policy for the current Android + Mother Desktop integration-test configuration.


## Follow-up conflict-semantics clarification — ADR-0006

ADR-0006 decision 4 refines the conflict algorithm recorded above. The Android + Mother Desktop two-app topology, offline queue, synchronization journal, retention, reconnect and UI rules remain in force. For approved owner-data, memory, settings and project-context entities, use local-first CRDT merge semantics; Mother Desktop coordinates the current exchange but must not discard concurrent valid Android operations through whole-record last-write-wins. Token ledger, VPN entitlement, device trust, audit, identity, credentials, permissions and task lifecycle remain outside generic CRDT/LWW and require authoritative domain transitions. See [Local-First Synchronization Semantics](../LOCAL_FIRST_SYNC_SEMANTICS.md) and [ADR-0006](0006-consolidated-owner-decisions-and-v1-scope.md).
