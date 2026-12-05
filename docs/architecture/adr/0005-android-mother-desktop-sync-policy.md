# ADR-0005: Historical Android–Mother Desktop synchronization decisions


## Owner-approved topology supersession — 2026-12-05

This section supersedes the conflicting application/runtime topology in this ADR and in any earlier description of the Stage 1 test pair:

- Stage 1 has exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**.
- **GLAFIRA Mother main Core is hosted on the server**, together with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces.
- GLAFIRA Server Desktop is a full desktop client with all ordinary Desktop functionality plus server-administration modules. Ordinary GLAFIRA Desktop is a later build/profile derived from the same modular codebase with server-administration modules excluded.
- There is no Stage 1 local Mother Core sidecar inside the Desktop client and no separate third Server client application.

The historical local-core topology, independent Android/Mother local-core authority, laptop-offline behavior and Mother Desktop journal location are **not active implementation requirements** for Stage 1. The owner-approved **1 MiB configurable outbox limit and queue-full warning/blocking/preservation behavior apply to Android only**; no matching Server Desktop limit is approved. The **90-day full journal retention without archive** remains a policy constraint mapped to server-owned journal storage. Credentials, API keys and other secrets must be rejected/redacted before journal persistence. The server-authoritative Bridge design must define the remaining ownership, wire, offline-write catalogue, acknowledgement, conflict, anti-resurrection and retention implementation details before implementation.

This supersession changes architecture direction only. It does not assert that server hosting, authentication, Bridge, models, storage or either application is implemented.

- **Status:** Historical owner decisions; topology and local synchronization model superseded for Stage 1
- **Original decision date:** 2026-12-04
- **Decision owner:** Repository owner
- **Related decisions:** ADR-0001, ADR-0002, ADR-0003, ADR-0006 and ADR-0007. Stage 1 authority is defined by the accepted server-hosted topology supersession in ADR-0006/0007. The detailed [Client ↔ Server Synchronization Semantics](../LOCAL_FIRST_SYNC_SEMANTICS.md) correction was merged in P0.1-G (#113) and is the Stage 1 synchronization reference. The current [WS07 Bridge workstream README](../../../07-device-bridge-network/README.md) summarizes the same server-authoritative client/server boundary. 
- **Scope:** Historical Android + Mother Desktop local integration-test proposal; not a current Stage 1 implementation contract
- **Refinement:** The 2026-12-05 server-hosted topology supersedes the local-Core topology, local endpoint authority and the former Mother Desktop location for the journal. Preserve the owner-approved **Android-only** 1 MiB configurable outbox limit and queue-full behavior, plus the 90-day full synchronization-journal retention, as policy constraints unless separately revised; map them to the Android outbox and server-owned journal respectively. No equivalent Server Desktop outbox limit is approved. The old laptop-offline and local Core authority rules remain superseded.

## Historical context and decisions — not active Stage 1 requirements

> **HISTORICAL / SUPERSEDED.** The following 2026-12-04 context and detailed decisions are retained for audit traceability only. They describe two local runtimes and synchronization to a local Mother Desktop endpoint. They must not be implemented as Stage 1 requirements or used to override the 2026-12-05 server-hosted Mother topology. The old local endpoint, journal location, laptop-offline authority and local SQLite/Core boundaries are not current Stage 1 contracts. The owner-approved **1 MiB initial configurable Android outbox limit**, Android queue-full warning/blocking/preservation behavior, and **90-day full synchronization-journal retention without archive** remain policy constraints unless separately changed by an owner-approved decision; map the outbox to Android and the journal to server storage. No matching Server Desktop outbox limit is approved. They do not preserve Mother Desktop as the journal authority.

The owner originally proposed a two-application integration-test setup: GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop, communicating through Bridge. Each application was described as having a local runtime/core and SQLite database. This historical proposal was superseded by the server-hosted Stage 1 topology.

## Historical decision record — not active Stage 1 requirements

### 1. Historical application topology and offline operation — owner decision 20

- The former test pair was **GLAFIRA Android** and **GLAFIRA Mother Desktop**.
- Android runs on the phone; Mother Desktop runs on the Windows laptop.
- The applications communicate through the separate **Bridge** transport layer, using the already selected **REST + WebSocket** communication approach.
- There is **no third, separately deployed GLAFIRA Server application** in this current test configuration.
- Mother Desktop contains its own small local Mother core; Android contains its own mobile core.
- Each device keeps its own local SQLite database.
- The former design required Android to continue operating with its own core, local data and whatever local AI capabilities/models were actually available on the phone when the laptop/Mother Desktop was shut down or unreachable.
- When connectivity returns, Bridge automatically resumes synchronization.
- This decision does not claim that every AI feature is available offline: capabilities requiring a model or service that is not present locally remain unavailable until that dependency is available.

### 2. Conflict authority — historical decision, refined by ADR-0007

The original Mother-wins rule below is superseded by [ADR-0007 decisions 4 and 7](0007-core-server-bridge-security-release-decisions.md). For shared user-owned records, the former policy specified applying valid CRDT merge semantics first, then using domain-specific conflict policy. Mother Desktop was the local coordination endpoint in that historical profile, but was not to silently replace concurrent Android changes. Security/economic domains use their designated authoritative Core/domain service and are excluded from generic client-side merge.

The original owner answer is retained here only as decision history, not as the active conflict algorithm.

### 3. Offline change queue — owner decisions 22, 27–29

- The former policy required Android to persist eligible outbound changes locally in its SQLite-backed Bridge Outbox/queue while Mother Desktop was unavailable.
- The queue was required to be retained until connectivity returned and synchronization/reconciliation could proceed; pending changes were not to be silently discarded.
- The initial maximum queue size is **1 MiB**.
- The owner may manually increase the configured queue limit in GLAFIRA settings.
- The application warns the owner as the queue approaches its configured limit.
- When the queue reaches its limit, Android blocks **new changes that require synchronization** until capacity is available. It must not block unrelated local functionality or changes that are explicitly device-local.
- Existing queued changes remain preserved.
- After reconnection, queued changes were required to be delivered automatically and conflicts were to follow the historical Mother Desktop coordination rule in section 2.

The 1 MiB value is the initial configurable operational limit, not permission to truncate, overwrite or delete queued records.

### 4. Synchronization journal and retention — owner decisions 23–25

- **Historical only:** the former policy required the full synchronization history to be stored only on GLAFIRA Mother Desktop. This storage location is superseded; Stage 1's authoritative journal is server-owned.
- The journal was required to record synchronization changes/events, timestamps, outcomes and conflicts, with enough diagnostic context to investigate failures.
- Android was specified to retain only the minimal technical state required for reliable queue/outbox operation, retries and delivery acknowledgements, and not to maintain a second full synchronization history.
- The historical policy required Mother Desktop to retain synchronization history for **90 days**. Under Stage 1, the full journal is server-owned and follows this owner-approved 90-day policy unless the owner revises it.
- The historical policy specified automatic deletion of entries older than 90 days **without archival**.

### 5. Notifications and status visibility — owner decisions 26 and 31

- The policy required owner notifications about synchronization **errors and conflicts**.
- The policy did not require a notification for every successful synchronization.
- Successful synchronization was specified to be represented by the ordinary status in the interface.
- **Historical UI rule only:** queue size and remaining capacity were specified to be displayed only in GLAFIRA Mother Desktop. This placement is not a Stage 1 requirement; the current Android outbox UI and Server Desktop administrative visibility must be specified in the relevant client UI contract.

### 6. Synchronization trigger — owner decision 32

The former policy specified automatic synchronization and no owner-facing manual “Synchronize now” command in that configuration. Synchronization was required to resume after connectivity was restored and safely retry pending work without duplicating committed changes.

## Historical implementation assumptions — superseded for Stage 1

The following implementation boundaries describe the former local two-device test profile and are not current Stage 1 deployment requirements:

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
- Conflict reconciliation must be atomic per record/operation where supported. If the authoritative server cannot provide a durable response, the client must retain the pending item and reconcile/query status rather than guess.
- Queue-full handling must preserve already queued work and clearly report why synchronization-dependent changes are temporarily blocked.
- The server-owned synchronization journal must not persist credentials, API keys or other secrets; reject or redact them before the durable commit.

## Consequences

### Positive
- The former design was intended to let Android remain useful when the laptop was off or disconnected.
- The former test setup was specified as a two-application system without a third server product.
- The former policy specified deterministic shared-data conflict resolution.
- Offline changes were required to be retained for later reconciliation.
- The former policy specified that the project owner could monitor queue pressure from Mother Desktop; current Stage 1 UI placement remains to be specified.

### Trade-offs
- Mother Desktop availability is required to resolve conflicts in shared data.
- The former policy required Android to temporarily block new synchronization-dependent changes when its configured queue limit was reached.
- The former 90-day, non-archived retention policy was expected to limit long-term forensic history.
- The queue limit and its accounting unit need precise implementation and test coverage.

## Historical acceptance criteria — not Stage 1 acceptance criteria

The following criteria applied only to the superseded local integration-test configuration:

- The former acceptance criteria required a test run to operate with only GLAFIRA Android and GLAFIRA Mother Desktop, without a third GLAFIRA Server application.
- The former acceptance criteria required Android to continue local operation with the laptop powered off.
- The former acceptance criteria required reconnection to trigger automatic synchronization without a manual command.
- The former acceptance criteria required a shared-record conflict to resolve in favor of Mother Desktop even when the Android edit had a later timestamp.
- The former acceptance criteria required Android-only records outside the shared-data catalogue to remain local.
- The former acceptance criteria required pending outbound changes to survive process restart and network loss.
- The former acceptance criteria specified an initial 1 MiB queue limit that the owner could increase.
- The former acceptance criteria required approaching/full queue warnings and blocking without deleting queued work or disabling unrelated local functions.
- The historical acceptance criteria required full synchronization history to exist only on Mother Desktop, to be retained for 90 days and to be deleted without archive after expiry. Stage 1 server-owned journal retention is specified separately in the supersession section above.
- The historical policy required only synchronization errors and conflicts to trigger owner notifications.
- Historical only: queue size and remaining capacity were specified to be visible only in Mother Desktop; this is not a Stage 1 acceptance criterion.
- Any historical success/failure claim required test evidence; this ADR itself does not assert that implementation is complete.

## Approval

- **Owner decisions recorded:** 20–32.
- **Decision date:** 2026-12-04.
- **Status:** Accepted on 2026-12-04 as the owner-approved policy for the then-current Android + Mother Desktop integration-test configuration; historical and superseded for Stage 1.


## Historical follow-up conflict-semantics clarification — ADR-0006 (superseded for Stage 1)

The earlier ADR-0006 refinement of the Android + Mother Desktop two-local-Core exchange is retained as historical decision context only. Its local-first CRDT exchange and Mother Desktop coordination model do not define the Stage 1 client/server protocol. Current Stage 1 authority, operation-log/tombstone semantics and durable ACK requirements are governed by ADR-0006 and ADR-0007. The detailed [Client ↔ Server Synchronization Semantics](../LOCAL_FIRST_SYNC_SEMANTICS.md) document was reconciled and merged in P0.1-G (#113); use it as the Stage 1 synchronization reference. The old local-Core profile in this ADR remains historical and superseded. Token ledger, VPN entitlement, device trust, audit, identity, credentials, permissions and task lifecycle require authoritative server-side domain transitions.
