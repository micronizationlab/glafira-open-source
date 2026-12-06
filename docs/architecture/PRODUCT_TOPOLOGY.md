# GLAFIRA Product Topology

**Status:** canonical product boundaries; Stage 1 topology is governed by the owner-approved 2026-12-05 supersession in ADR-0005, ADR-0006 and ADR-0007.
**Active delivery scope:** WS00–WS12. **WS13–WS16 remain frozen until v1.0.**
**Stage 1 user-facing applications:** GLAFIRA Android and GLAFIRA Server Desktop.

This document defines product groups and logical architecture boundaries. It is not a deployment manifest and does not claim that any described component is implemented.

## Stage 1 topology — controlling decision

The owner-approved 2026-12-05 topology supersession in [ADR-0007](adr/0007-core-server-bridge-security-release-decisions.md), repeated in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md) and [ADR-0006](adr/0006-consolidated-owner-decisions-and-v1-scope.md), controls over all earlier local Mother Desktop test-profile descriptions and supersedes conflicting Stage 1 local-Core, client-authority and Mother-Desktop-runtime wording in older architecture documents, contracts and ADRs. Until each affected document is reconciled on `main`, those conflicting passages are historical and are not implementation authority. Compatible security and protocol constraints remain active unless explicitly superseded; in particular, ADR-0008 remote-access security requirements remain in force.

- Stage 1 has exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**.
- **GLAFIRA Mother main Core** runs on the server with the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces.
- **GLAFIRA Server Desktop** is a full desktop client: it provides ordinary Desktop user-facing capabilities plus server-administration modules.
- Later ordinary **GLAFIRA Desktop** is a build/profile from the same modular client codebase with server-administration modules excluded. It is not a separate Stage 1 application.
- The server is execution infrastructure, not a third user-facing application.
- The owner's own computer is the initial physical server node and runs Mother Core as a separate server process. There is no Mother Core sidecar inside the Server Desktop client process; the desktop client may coexist on the same physical computer without hosting or supervising Core.
- Android and Server Desktop are authenticated clients. Neither becomes authoritative when the server is unavailable.

The older Android + Mother Desktop local-core test topology is historical and is superseded for Stage 1. Its laptop-offline authority, two independent local authoritative cores, local sidecar lifecycle and Mother Desktop journal location are not active implementation requirements. The owner-approved 1 MiB configurable outbox limit and queue-full behavior apply to the Android client outbox only; they do not depend on or reinstate the former Mother Desktop endpoint. No equivalent Server Desktop outbox limit is approved. The owner-approved 90-day full synchronization-journal retention without archive is retained as a Stage 1 requirement and mapped to server-owned storage under the 2026-12-05 Stage 1 clarification to ADR-0006; it does not reactivate Mother Desktop as journal authority. Exclude secrets before journal persistence. Implementers must follow the reconciled ADR-0005/ADR-0006 wording and the server-side synchronization contract. Do not combine the old and new topologies into a hybrid. Any later local-only profile requires a separate owner-approved decision.

### Server outage behavior

When the server is unavailable, Android retains its owner-only local credential vault, local settings, notes/drafts, permitted files and OS-authorized phone capabilities; an installed local model may perform explicitly local tasks. These functions remain available whether the public internet is available or not. Cached server data is read-only and freshness-labelled. Server-dependent work remains pending/unavailable. No client starts a local authoritative Mother Core or claims server-side completion. Reconnection authenticates, revalidates revocation/expiry, applies idempotency and reconciles uncertain outcomes without duplicate side effects.

## Five product groups

The product family contains five logical product groups. The table does not mean five independent services or five Stage 1 applications.

| Product group | Form / Stage 1 status | Primary responsibility | Does not own |
|---|---|---|---|
| GLAFIRA Mobile | Android Stage 1; iOS later/frozen | Mobile interaction, owner-only local credential vault, Android OS-authorized phone operations, device permissions, presentation state, permitted cache/drafts and authenticated client requests | Shared server identity, global task truth, policy authority or Agent host privileges |
| GLAFIRA Desktop | Windows client codebase; Stage 1 ships as Server Desktop | Desktop interaction, local files/workflows, user-level views, permitted local cache and drafts; Server Desktop additionally exposes authorized server administration | Mother Core execution or independent server authority |
| GLAFIRA Mother | Server-hosted runtime in Stage 1 | Shared orchestration, durable task lifecycle, device registry, policy enforcement, server model/tool adapters and authoritative domain services | User-facing Windows GUI administration; arbitrary client-side authority |
| GLAFIRA Mother Console | Not a separate Stage 1 application; its approved administration functions are integrated into Server Desktop | Historical product concept for privileged configuration, monitoring, backup/restore, deployment and Agent inventory. Stage 1 uses the Server Desktop application identity with a separately authenticated administrator session and narrowly scoped server-side permissions; no separate Console app ID, signing identity, credential store or update channel is shipped. | Ordinary user chat or independent authority outside server policy |
| GLAFIRA Agent | Not a Stage 1 user-facing application; separately scoped node runtime only when approved | Bounded local execution on enrolled nodes, health/capability reporting, resource enforcement, isolated workspace and signed result submission | Global task ownership, identity authority, permission issuance, ledger mutation or self-granted privileges |

### Product identity and trust separation

- Each shipped application/runtime has an explicit identity, release artifact, update policy and capability manifest.
- User sessions, administrator sessions, server service identities and Agent node credentials are distinct.
- Server Desktop administration controls are enforced by server-side authorization. Hiding a UI control is not authorization. Critical administrative operations require fresh step-up authentication under ADR-0008, even while the full privilege matrix remains open.
- Agent OS-specific privileged adapters are isolated from its protocol and task parser.
- An Agent implementation for one operating system does not imply support for another.
- Do not create or ship a separate Mother Console application in Stage 1 unless the owner explicitly reopens the product boundary.

## Interaction and authority model

1. Android and Server Desktop are authenticated user clients of the server-hosted Mother.
2. Mother is the server-side policy, execution and durable-state authority. Bridge is a transport/synchronization boundary, not an authorization authority.
3. Mother owns server-side identity, device trust, credentials, permissions, task lifecycle, server memory/project data, agent execution and audit as assigned by domain contracts.
4. Security/economic records use their designated authoritative domain transitions; they are not generic client-side CRDT or last-write-wins data.
5. Android additionally owns its owner-only local credential vault, local settings, permitted phone-operation state and explicitly local device data. Android and Server Desktop own their permitted presentation state, drafts/cache/outbox. These local domains do not confer server authority.
6. Every synchronized domain must specify server authority, client write permissions, conflict policy, deletion behavior and offline semantics.
7. Agent, if introduced, enrolls with a distinct node identity. Mother assigns signed, scoped and expiring task manifests; Agent validates signature, local policy, consent and resource budget before execution.
8. Agent reports results idempotently. A revoked, expired or disconnected Agent cannot accept new privileged work; running-work cancellation and reconciliation require explicit policy.
9. Clients may request authorized pause/revocation actions through APIs; they do not open arbitrary shells on Agent nodes.
10. Operational metadata is the default for administration views. Private prompts, personal memory and customer dossiers require a separately scoped permission and audited purpose.

## Five-plane system architecture

The five logical planes describe responsibility and contract boundaries, not five independently deployed services.

| Plane | Responsibility | Boundary |
|---|---|---|
| **GLAFIRA Core** | Orchestration, identity and policy authority, durable task decisions, authorization and audit | Owns shared/server authority; delegates transport, model execution and node work |
| **Bridge** | Secure exchange between clients and server: pairing/enrollment, authenticated transport, synchronization and delivery | Transports versioned messages; does not become policy, identity or ledger authority |
| **Clients — Android / Server Desktop** | User interaction, local permissions, status, approvals and bounded client-side capabilities | Authenticated clients; local state is not a second authoritative Core |
| **Intelligence Center** | Model routing, model/runtime adapters, knowledge/retrieval, evaluation and quality measurement | Supplies capabilities to Core through versioned interfaces; model output cannot grant permissions |
| **Commercial Network** | Token ledger/economy, VPN entitlements/services, billing/payment integration and B2B interfaces | Separate commercial domain with its own ledger, entitlements, authorization, audit and legal/security gates; frozen until authorized scope reopening |

### Relationship between planes and products

- Core may initially be a modular monolith hosted on the server; logical planes do not mandate microservices.
- Bridge is a logical subsystem and protocol boundary, not another user-facing product.
- Android and Server Desktop are clients, not independent sources of truth.
- Intelligence Center is a logical capability plane, not a synonym for Core and not necessarily a separately deployed service in the first release.
- Commercial Network is a logical product/domain plane. Token, VPN, billing and B2B concerns must not become client-side business authority or be mixed into model inference.
- Mother Console is not an additional Stage 1 application; its approved server-administration functions belong to Server Desktop unless a later owner decision says otherwise.

The first vertical slice uses only the minimum interfaces required across these planes. Do not implement all planes as separately deployed microservices.

## Product-to-workstream ownership

This table assigns logical ownership only. It must be reconciled with the active WS charter and implementation register; it does not authorize frozen workstreams or claim implementation.

| Product / boundary | Primary WS responsibilities |
|---|---|
| Android client | WS02 client inference adapter where approved, WS03 permitted local knowledge/cache, WS04 client outbox/drafts, WS06 device-side controls, WS07 Bridge client, WS08 client backup/restore, WS09 mobile UI, WS10 capture/playback, WS11 client telemetry, WS12 mobile release |
| Server Desktop client | WS03 permitted local presentation state/cache/drafts, WS04 pending client submissions only (no approved fixed outbox cap), WS05 administration API client where approved, WS06 privileged operator identity/UI, WS07 secure server connection, WS08 server backup/restore controls, WS09 desktop user/admin UI, WS11 operational dashboards, WS12 desktop release/update administration |
| Mother server runtime | WS01 orchestration, WS02 server inference gateway, WS03 authoritative server memory/data, WS04 durable shared workflows, WS05 shared connectors, WS06 identity/policy authority, WS07 Bridge/API and control plane, WS08 server data/recovery, WS11 service observability, WS12 server deployment |
| Agent node runtime (future/conditional) | WS01 task protocol adapter only, WS02 optional local inference capability, WS04 assigned-attempt execution only, WS05 allow-listed tools, WS06 node identity/local policy, WS07 authenticated node channel, WS08 task-artifact handling, WS09 headless status/configuration, WS11 node telemetry, WS12 signed install/update |

WS13–WS16 remain frozen until v1.0. Archived specifications do not authorize implementation.

## Implementation boundaries and open specifications

The topology is decided; these implementation/deployment details are not selected merely by this document:

- Exact server OS, CPU/GPU/RAM/storage and process supervisor. Physical location/ownership is resolved: the owner's own computer is the initial Stage 1 server node.
- Model identities and specialization are owner-approved (Qwen2.5-14B-Instruct primary; Qwen2.5-Coder-14B/7B specialized). Exact revisions/digests/licenses, hardware profiles and measured concurrency limits remain evidence gates.
- Server API and Bridge contract: authentication, device identity, TLS, event schema/versioning, idempotency, durable ACK, tombstones, retries, conflict policy and offline write catalogue. Contracts v1 remains frozen; Contracts v2 defines the server-facing idempotency baseline.
- Server persistence schema and division between authoritative PostgreSQL data and client-local SQLite/cache/drafts.
- Durable task scheduler, cancellation, restart recovery, concurrency and resource budgets.
- Server backup/restore destination, encryption/key lifecycle, retention, integrity and tested recovery. Initial RPO ≤24h / RTO ≤8h targets are approved; restore-drill evidence remains open.
- Server Desktop administration privilege matrix remains to be specified. Fresh step-up authentication for critical administrative operations remains mandatory under ADR-0008 and is not an open decision.

Do not infer exact hardware capacity, server OS or process supervisor before inventory and tests. The initial host is the owner's own computer; no paid hosting is required. Public network exposure remains disabled by default and remote access is opt-in under ADR-0008.

## Non-goals and rollout

- No Stage 1 local Mother Core sidecar in Server Desktop.
- No client-side failover that silently assumes server authority.
- No separate Stage 1 GLAFIRA Server user-facing app in addition to Server Desktop.
- No separate Stage 1 Mother Console application unless explicitly re-approved.
- No requirement for five independent services or one service per workstream.
- No automatic file-byte replication from memory synchronization; large payloads require a separate content/storage policy.
- No implementation of WS13–WS16 before v1.0 and the explicit reopening gate.
- No claim that a documented component, security control or integration is already implemented.

See [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md), [Agent Security and Lifecycle](AGENT_SECURITY_LIFECYCLE.md), [Backup and Restore Verification](BACKUP_RESTORE_VERIFICATION.md), [Performance Benchmark Plan](PERFORMANCE_BENCHMARK_PLAN.md) and [ADR-0007](adr/0007-core-server-bridge-security-release-decisions.md) for the canonical Stage 1 topology. [Product Scope Freeze](PRODUCT_SCOPE_FREEZE.md) remains authoritative for freeze and reopening gates only; its earlier topology descriptions are historical and superseded by this document and the controlling ADRs.
