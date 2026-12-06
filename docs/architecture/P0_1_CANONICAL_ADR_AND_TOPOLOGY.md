# P0.1 — Canonical ADR and Stage 1 topology baseline

- **Status:** reconciliation baseline for owner review; documentation work only
- **Prepared:** 2026-12-05
- **Repository baseline:** `main` at `dffcd5a669089bb4aa2ee2d1b59d66ee5ab62bcd`
- **Working branch:** `docs/p0-1-canonical-baseline`
- **Purpose:** establish one unambiguous reading of the accepted ADRs, identify exact conflicting documents, and define separate correction units before implementation.

> This document does not claim that any runtime, server, application, model, database, Bridge, backup, security control or deployment is implemented. It records the current documented decision baseline and the work required to make the documentation agree with it.

## 1. Executive result

The three architecture audits converge on a contract-first, policy-controlled architecture and staged delivery. The owner-approved server-hosted topology was recorded on 2026-12-05 and clarified on 2026-12-06: the owner's own computer is the initial physical server node, Android has three connectivity states and an owner-only local credential vault, Qwen is the primary self-hosted model, and the initial RPO/RTO targets are 24/8 hours. The original ADR approval metadata remains unchanged. Older local-Core and optional-server descriptions are historical where they conflict with these later owner decisions.

**For Stage 1, the controlling baseline is the latest owner-approved clarification dated 2026-12-06 in ADR-0007, read together with ADR-0001, ADR-0006 and ADR-0008. The 2026-12-05 topology supersession sections remain in force where compatible; original ADR approval metadata is preserved:**

- Exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**.
- The **GLAFIRA Mother main Core** runs on the owner's own computer as the initial server node, alongside PostgreSQL, self-hosted Ollama and owner-approved model profiles. The host's exact OS/hardware remains to be inventoried.
- **GLAFIRA Server Desktop** is a full desktop client: it includes ordinary Desktop user functionality plus server-administration modules.
- The later ordinary **GLAFIRA Desktop** is a build/profile from the same modular codebase with server-administration modules excluded. It is not a separate Stage 1 application.
- The server is execution infrastructure for Mother, not a third user-facing application.
- There is **no local Mother Core sidecar hosted by Server Desktop** in Stage 1.
- Android and Server Desktop are authenticated clients of the server-hosted Mother. Neither client becomes authoritative when the server is unavailable.
- During a server outage, Android retains its owner-only local credential vault, settings, notes/drafts, permitted files, OS-authorized phone operations and optional installed local inference, whether or not internet access exists. Server-dependent work remains pending/unavailable; clients never become shared Mother authority.

This supersedes the earlier Stage 1 arrangement of Android + Mother Desktop with a local sidecar, independent local cores and synchronization authority tied to the laptop. Do not combine the two arrangements into a hybrid unless a later owner-approved ADR explicitly defines such a topology.

## 2. Authority and precedence rules

Apply the following precedence when documents disagree:

1. **Newest explicit owner-approved topology supersession sections** in ADR-0007, ADR-0006 and ADR-0005 govern Stage 1 topology. The supersession sections are dated 2026-12-05; the original ADR approval metadata remains 2026-12-04 for ADR-0005/0006 and 2026-12-05 for ADR-0007. They supersede older conflicting text in the same ADRs and downstream specifications.
2. Other accepted ADR decisions remain valid only where compatible with those supersession blocks. In particular, ADR-0007's Stage 1 server-hosted Core boundary supersedes the local-sidecar implementation refinements incorporated from ADR-0009.
3. ADR-0003 continues to govern the accepted platform boundary (Windows Desktop + Android; iOS, Windows Agent and Web excluded from first release), but its product naming must be reconciled with the newer **Server Desktop** definition.
4. ADR-0001 and ADR-0002 continue to govern the accepted technology baseline where compatible. They do not independently authorize a local sidecar, a server deployment topology, or a change to the Stage 1 product boundary.
5. ADR-0008 continues to govern privacy, retention, backup and remote-access controls except where its earlier local-hosting path or sidecar lifecycle conflicts with the newer server-hosted Stage 1 decision. Those conflicting operational details require explicit mapping to the server boundary before implementation.
6. Proposals, research documents, audit recommendations and implementation examples do not override accepted ADRs.
7. Implementation status is determined by the Implementation Register and executable evidence, not by an accepted architecture decision or a specification.

A later dated supersession is not permission to silently rewrite the historical decision record. Keep superseded material clearly marked as historical and link it to the controlling ADR.

## 3. Canonical Stage 1 topology

```text
                 ┌─────────────────────────────────────────┐
                 │       GLAFIRA Mother — Server           │
                 │                                         │
                 │  Python/FastAPI Core (accepted stack)   │
                 │  Three owner-selected model runtimes    │
                 │  Persistent memory / data storage       │
                 │  Bot containers / isolated workspaces   │
                 │  Policy, identity, task and audit owner │
                 └───────────────────┬─────────────────────┘
                                     │
                         authenticated service boundary
                           + Bridge contracts (to specify)
                            ┌────────┴────────┐
                            │                 │
                    ┌───────▼──────┐  ┌───────▼─────────────┐
                    │ GLAFIRA      │  │ GLAFIRA Server      │
                    │ Android      │  │ Desktop             │
                    │ user client  │  │ full user client +  │
                    │              │  │ server admin UI     │
                    └──────────────┘  └─────────────────────┘

       Later ordinary GLAFIRA Desktop = same modular client
       codebase/profile with server-admin modules excluded.
       It is not a third Stage 1 application.
```

The diagram records logical responsibilities. Physical ownership is resolved: the owner's own computer is the initial server host, with no rented server or paid cloud dependency. Exact OS, hardware capacity, network exposure, process supervisor, container runtime and deployment packaging remain evidence/deployment details.

### 3.1 Product and runtime boundaries

| Element | Stage 1 status | Canonical responsibility |
|---|---|---|
| GLAFIRA Android | Active user-facing application | Mobile interaction, local UI state, permissions, permitted cache/drafts and authenticated requests |
| GLAFIRA Server Desktop | Active user-facing application | Full desktop user functionality plus privileged server-administration modules, subject to server-side authorization |
| GLAFIRA Mother Core | Active server runtime target | Server-side policy/execution boundary, durable task lifecycle and authoritative server data |
| Mother server infrastructure | Required execution environment | Hosts Mother Core, three selected model runtimes, persistent storage, bot containers and isolated workspaces |
| Ordinary GLAFIRA Desktop | Later profile | Same modular codebase with server-administration modules excluded |
| GLAFIRA Bridge | Required logical transport boundary | Authenticated, versioned transport and synchronization; not an independent authorization authority |
| GLAFIRA Mother Console | Not a separate Stage 1 application unless separately re-approved | Do not conflate it with Server Desktop; reconcile its administration functions into the approved Server Desktop boundary |
| GLAFIRA Agent | Not a Stage 1 user-facing application | Any execution node must remain separately scoped, enrolled, authorized and isolated; no autonomous expansion of scope |
| iOS, Windows Agent app, Web | Excluded from first release by ADR-0003 / scope decisions | Later work only after the applicable acceptance/reopening gates |

### 3.2 Authority and outage semantics

- Mother server is authoritative for server-side identity, device trust, credentials, permissions, task lifecycle, server memory/project data, agent execution and audit, as assigned by domain contracts.
- Security/economic records use their designated authoritative domain transitions. They are not generic client-side CRDT or last-write-wins data.
- Android owns its device-local credential vault, local settings, permitted phone-operation state, drafts/cache/outbox and presentation state. Server Desktop owns its permitted local presentation state/cache/drafts. These local domains do not confer server authority; shared identity, tasks, permissions, memory and audit remain Mother-owned.
- A client must not execute a server-only task, mutate authoritative state, or claim successful completion while the server is unavailable.
- Reconnection must authenticate again, enforce revocation/expiry, apply idempotency and reconcile unknown outcomes without duplicating side effects.
- Bridge transports and validates versioned operations; it does not grant identity, permissions, entitlements, task authority or ledger authority.
- The synchronization principles are accepted: versioned operation log, idempotency, durable ACK after commit, tombstones, anti-resurrection and domain-specific conflict handling. Exact wire schemas/cursors, TLS/device enrollment, retry/dead-letter implementation and per-domain offline write catalogue remain to be specified.

## 4. ADR register — current normative reading

| ADR | Decision retained | Required interpretation / correction |
|---|---|---|
| ADR-0001 | Accepted v0.1 technology and model baseline: Python 3.12/FastAPI Core; PostgreSQL for server-authoritative persistence; Redis transient only; Ollama server inference; Android Kotlin + llama.cpp | Preserve accepted stack where compatible. Explicitly map model/runtime responsibilities to the server-hosted Mother. Do not infer deployment hardware or local desktop sidecar from the stack ADR. |
| ADR-0002 | Python backend and Kotlin Android client boundary; no Python interpreter packaged in Android | Remains valid. Clarify that Android is a client of server-hosted Mother for Stage 1; client-side local features do not create a second authoritative Core. |
| ADR-0003 | First-release platforms Windows Desktop + Android; Core Foundation is internal to Core; Bridge is a separate logical transport layer; Desktop is a standalone app | Rename/reconcile Stage 1 Windows application as **GLAFIRA Server Desktop**. iOS, Windows Agent and Web remain outside first release. |
| ADR-0004 | Independent owner accounts and isolation | Retain; map account/device/session ownership to server-hosted Mother and client-local credential handling. |
| ADR-0005 | New topology supersession section dated 2026-12-05 selects Android + Server Desktop clients of server-hosted Mother | This supersession controls topology. Preserve compatible owner-approved queue/journal/retention policy: the configurable initial 1 MiB limit and queue-full behavior apply to the Android outbox only; no 1 MiB cap is approved for Server Desktop. The owner-approved 90-day full-journal retention without archive is mapped to server-owned storage by ADR-0006 and the merged [Client ↔ Server Synchronization Semantics](LOCAL_FIRST_SYNC_SEMANTICS.md) (#113); exclude credentials, API keys and other secrets before persistence. The old Mother Desktop location and local-Core authority are superseded; do not discard the policy constraints. |
| ADR-0006 | New 2026-12-05 supersession selects server-hosted Mother and Server Desktop; RRS and WS13–WS16 remain frozen until v1.0 | Topology supersession controls. Preserve compatible owner decisions and scope freeze. Reconcile older decisions describing local Mother Desktop as the Stage 1 host. |
| ADR-0007 | Owner-approved topology supersession (2026-12-05) plus the owner-approved autonomy/model/recovery clarification (2026-12-06) define the Stage 1 server host, three connectivity states, identity chain, model policy and recovery targets | Highest-detail controlling Stage 1 runtime/authority statement. Retain versioned operation log + tombstones, at-least-once delivery, idempotent processing, domain-specific conflict rules and durable ACK after commit. Contracts v2 adds a durable operation receipt and 90-day retry horizon. Earlier local sidecar and ADR-0009 lifecycle details are historical for Stage 1. Remaining exact wire/cursor and implementation evidence remain open. |
| ADR-0008 | Privacy, retention, backup, remote access and contribution governance | Retain compatible controls. Sections that assume Mother Desktop hosts the local Core or that Tauri supervises the Stage 1 Core must be marked historical/superseded and rewritten against server-hosted Mother. |
| ADR-0009 | React/TypeScript/Vite client stack, loopback local sidecar, Tauri-supervised Core, operation log, per-event ACK, SQLCipher target, worker isolation | Retain compatible protocol-level operation-log, tombstone, at-least-once/idempotent delivery and durable per-event ACK rules as settled requirements. The loopback-only Mother↔local-Core design and Windows Job Object sidecar lifecycle are superseded for Stage 1 by ADR-0007. Only remaining remote transport, wire-schema and client/server placement details require mapping; keep encryption and worker-isolation requirements within their approved boundaries. |

## 5. Contradiction register and separate correction units

The following are real documentation conflicts against the 2026-12-05 owner-approved Stage 1 topology. Corrections must be separate, reviewable changes; do not combine all files into one broad rewrite.

| ID | Exact document / location | Conflicting statement still present | Required correction |
|---|---|---|---|
| C-01 | `docs/architecture/PRODUCT_TOPOLOGY.md`, opening “Current Android + Mother Desktop test-profile override” | Says Stage 1 has Android + Mother Desktop, each with a local Core/SQLite, and Server is only a future profile. Later sections repeat that Mother Desktop is the local coordination endpoint. | Replace the Stage 1 override and current-test-topology conclusion with Android + Server Desktop clients of server-hosted Mother. Keep the five product-group taxonomy only after reconciling Mother Console vs Server Desktop and the later ordinary Desktop profile. Remove local-sidecar authority from active Stage 1 workstream mapping. |
| C-02 | `docs/architecture/PRODUCT_SCOPE_FREEZE.md`, “Delivery order” and “Active first-stage scope” | Defines Stage 1 as Android + Mother Desktop with local Core/SQLite on each and no server requirement. | Update only the Stage 1 topology and delivery wording to Android + Server Desktop + server-hosted Mother. Preserve RRS/WS13–WS16 freeze and all other compatible frozen-scope decisions. |
| C-03 | `docs/architecture/GLAFIRA_MOTHER_DESKTOP.md`, owner-approved banner and sections 1, 3.1, 3.2 | Top banner says server-hosted Mother, but the body calls Mother Desktop the app containing local Core sidecar, says each endpoint has local Core/SQLite, describes loopback communication, local/server switching and laptop-offline local authority. | Reframe the document as **GLAFIRA Server Desktop** specification. Separate client modules from server runtime infrastructure. Remove contradictory local-sidecar and loopback-only Stage 1 requirements; define server API/Bridge boundary as a specification gap. Keep the accepted React/TypeScript/Vite and Tauri client-shell choices only where still compatible; Tauri must not supervise the server-hosted Mother Core. |
| C-04 | `docs/architecture/ANDROID_BACKEND_BOUNDARY.md`, top “Current test profile” and sections 1, 2, 5 | Says two apps each have local Core/runtime and SQLite; Mother Desktop owns shared sync authority; local desktop sidecar is a valid endpoint. | Change Stage 1 to Android + Server Desktop as authenticated clients; define Android local storage as client-local data/cache/drafts, not authoritative Mother Core. Replace Mother Desktop local authority with server domain authority. Rewrite task, sync and outage rows to prohibit client authority failover. |
| C-05 | `docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md`, title/status and sections 1, 5, 6 | Treats the server as a future optional tier and describes the current two-app pair as phone + Mother Desktop local Core. | Mark earlier local/optional server topology as historical. Recast Stage 1 as server-hosted Mother; retain future local-only profile only as an unapproved future proposal. Reconcile authority, routing and outage behavior with ADR-0007. |
| C-06 | `docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md`, authority and retry semantics | Earlier model assigned a local Mother Desktop endpoint and local synchronization authority. | **Owner-approved corrections are recorded in PR #151:** three connectivity states; device-local credential vault and phone operations; durable server authority; 90-day retry/idempotency retention; expired operations are never replayed automatically. Remaining implementation details are per-client offline-write catalogue, TLS/enrollment, wire schemas/cursors, transaction boundaries and retry/dead-letter mechanics. |
| C-07 | `docs/architecture/adr/0008-privacy-backup-remote-access-and-contribution-governance.md`, sections 47–48 | Earlier text described Mother Desktop/local Core as the initial host. | **Updated in PR #151:** the owner's own computer is the initial server node; Server Desktop remains a separate client process. Exact OS/hardware/process supervisor remain evidence gates. RPO ≤24h/RTO ≤8h are approved targets; restore drills and key recovery remain required. |
| C-08 | `docs/architecture/adr/0009-mother-desktop-sync-encryption-decisions.md` and incorporated section in ADR-0007 | ADR-0009 specifies loopback HTTP and Tauri-supervised Windows local Core sidecar; ADR-0007 now explicitly supersedes those details for Stage 1. | Mark ADR-0009 as partially superseded. Retain the versioned operation-log + tombstone protocol and durable per-event ACK after receiver commit as settled requirements; their Stage 1 client/server mapping and detailed reconnect, cursor, tombstone and idempotency semantics are specified by merged [Client ↔ Server Synchronization Semantics](LOCAL_FIRST_SYNC_SEMANTICS.md) (#113). Retain SQLCipher for permitted client-side SQLite data and the worker-isolation requirements. Do not implement the loopback sidecar as Stage 1. |
| C-09 | `docs/architecture/adr/0003-first-release-platform-and-core-bridge-boundaries.md`, platform naming in section 1 and alternatives | Calls the Windows deliverable “GLAFIRA Desktop”, while the later owner decision makes the Stage 1 Windows client “GLAFIRA Server Desktop” and ordinary Desktop a later profile. | Add a dated clarification preserving the Windows + Android platform choice while adopting the Server Desktop Stage 1 product name and later ordinary Desktop build/profile. Do not reopen the platform choice. |
| C-10 | `docs/architecture/OWNER_DECISION_QUEUE.md`, entries for topology, Mother host, Core deployment and sync | Earlier decision questions/answers may still present local Mother Desktop and server-hosted Mother as unresolved alternatives. | Mark the owner decision as resolved by the topology supersession sections in ADR-0005/0006/0007. Keep only genuine implementation/deployment questions open; do not ask the owner to choose the topology again. |
| C-11 | `STATUS.md`, Selected MVP baseline, Workstream register and v0.1 delivery order | Active status register still says Android first, Desktop later, and WS12 is local/self-hosted deployment; its product sequence and deployment scope conflict with the accepted Stage 1 Android + Server Desktop clients of server-hosted Mother. | Reconcile product order, Server Desktop naming and WS12 deployment boundary with ADR-0001/0003/0007. Preserve selected stack, model baselines, frozen WS13–WS16 and implementation-status distinctions. |
| C-12 | `docs/dependencies/GLUE_PACK_MVP.md`, profiles and Mother Desktop boundary | Dependency register still treats Mother Local and Mother LAN as active required profiles and assigns the local sidecar and local SQLite authority to Mother Desktop; residual rows also describe SQLite memory authority, local Mother backup and local/self-hosted inference. | Resolved by [PR #142](https://github.com/micronizationlab/glafira-open-source/pull/142): local/LAN Mother profiles are historical/deferred for Stage 1; PostgreSQL is the server-authoritative memory/task store; SQLite is restricted to explicitly permitted client-local data; Mother Local backup and local task/memory authority are not Stage 1 deliverables. |
| C-13 | `README.md`, product summary, offline principle and Stage 1 roadmap | The former README described the Stage 1 pair as Android + Mother Desktop and treated the phone-first/local-authority proposal as current. | Resolved by [PR #140](https://github.com/micronizationlab/glafira-open-source/pull/140): README now identifies Android + Server Desktop as clients of server-authoritative Mother, Bridge/API as transport only, and the earlier phone-first proposal as historical. |
| C-14 | `docs/IMPLEMENTATION_REGISTER.md`, consolidated owner decisions and compatible implementation refinements | The former register mixed the 2026-12-04 local topology with current Stage 1 delivery order and did not distinguish implementation prerequisites from client delivery. | Resolved by [PR #141](https://github.com/micronizationlab/glafira-open-source/pull/141): the old snapshot is historical, Stage 1 clients are Android + Server Desktop, local Core remains separate groundwork, and delivery order follows ADR-0006. U-03 settles the server model identities; task-to-model routing, immutable manifest pins, capacity and lifecycle evidence remain open. |
| C-15 | `07-device-bridge-network/README.md`, current profile section; cross-references in ADR-0005/0007 and `LOCAL_FIRST_SYNC_SEMANTICS.md` | Before PR #143, the workstream README presented Android + Mother Desktop with two local Core/SQLite authorities, Mother Desktop conflict preference and local journal storage as current; supporting ADR/reference lines also described ADR-0005 as normative for that local profile or said the #113/Bridge README update was pending. | Resolved by [PR #143](https://github.com/micronizationlab/glafira-open-source/pull/143): the active profile now describes Android + Server Desktop as authenticated clients of server-hosted Mother; the former two-local-Core arrangement remains historical; the Android-only 1 MiB outbox, server-owned 90-day journal, durable per-event ACK/idempotency and stale cross-references are aligned. |
| C-16 | `docs/architecture/ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md` and `ARCHITECTURE_AUDIT_02_OWNER_REQUIREMENTS_INTEGRATION.md`, dated 2026-12-04 clarification sections | Both audit documents still contain end sections that describe Android + Mother Desktop with two local Core/SQLite authorities, laptop-offline operation, Mother Desktop conflict preference and the server as future optional; the wording is not normative but is not labelled superseded by the 2026-12-05 owner decision. | Resolved by [PR #144](https://github.com/micronizationlab/glafira-open-source/pull/144): preserve the original audit findings and clarification text, add explicit dated supersession notes, and state that the old local profile is historical audit evidence only; Stage 1 is Android + Server Desktop clients of server-hosted Mother. |
| C-17 | `MASTER_ROADMAP.md`, current delivery sequence, optimization path, hybrid track, product sequence and dated 2026-12-04 scope blocks | Roadmap still presents Stage 1 as Android + Mother Desktop with two local cores, treats server pairing as optional, delays the Mother Core until after Android/Desktop, and retains old local authority as current acceptance language. | Resolved by [PR #145](https://github.com/micronizationlab/glafira-open-source/pull/145): current roadmap now follows ADR-0006/0007; server-hosted Mother is the Stage 1 authority, Android + Server Desktop are clients, Android-local inference remains a bounded client capability, and the 2026-12-04 local topology is explicitly historical. |

### 5.1 Documents that should not be rewritten wholesale

- `docs/architecture/adr/0005-android-mother-desktop-sync-policy.md`, `0006-consolidated-owner-decisions-and-v1-scope.md` and `0007-core-server-bridge-security-release-decisions.md` already contain the controlling dated supersession. Their historical sections should remain as decision history; only cross-links, status metadata or clearly contradictory active wording should be clarified, never erase the accepted history.
- `docs/architecture/adr/0001-mvp-stack-and-models.md`, `0002-python-backend-kotlin-android-client.md` and `0004-independent-owner-accounts-and-isolation.md` should be changed only if a specific line conflicts with the controlling topology. Do not reopen accepted stack or identity decisions.
- Audit documents remain evidence and recommendations, not normative product specs. Add a short “superseded by owner decision 2026-12-05” note where needed; do not rewrite the audit conclusions to imply they originally selected the later topology.

## 6. Decisions retained from the three audits

The following principles are common to the audits and compatible with the current ADR baseline:

1. Contract-first boundaries and one clearly assigned authority per domain.
2. Core as a modular monolith initially; logical planes are not a requirement for microservices.
3. Bridge is transport and synchronization, not policy authority.
4. Deterministic authorization, least privilege, auditability and explicit revocation.
5. Model output is never authorization for a side effect.
6. Local/remote data egress must be visible, consented and policy-checked.
7. Synchronization and backup are separate systems with separate integrity and recovery rules.
8. Durable task lifecycle, idempotency, bounded retries, checkpoints and safe reconciliation.
9. Runtime/security/performance claims require executable evidence; documents and successful narrow CI checks are not proof of product readiness.
10. Keep the initial scope narrow; RRS and WS13–WS16 remain frozen until v1.0 and the explicit reopening gate.

## 7. Unresolved implementation/deployment decisions

The topology decision itself is treated as resolved. The following are not resolved merely by selecting server-hosted Mother:

| ID | Open item | Required evidence / decision boundary |
|---|---|---|
| U-01 | Physical server location and ownership | **RESOLVED 2026-12-06:** the owner's own computer is the initial Stage 1 server node; no rented server or paid cloud is required. Exact hardware/OS/capacity remains under U-02. |
| U-02 | Server OS, CPU/GPU/RAM/storage and process supervision | **PARTIALLY OPEN:** inventory the owner's actual computer and prove capacity for PostgreSQL, Mother Core, Ollama and at least two concurrent model workloads; pin the tested OS/process supervisor and document the recovery runbook. Do not assume Windows or Linux before inventory. |
| U-03 | Deployment pinning and capacity/lifecycle for the accepted model set | **MODEL IDENTITIES RESOLVED:** Qwen2.5-14B-Instruct is primary; Qwen2.5-Coder-14B and Qwen2.5-Coder-7B are specialized profiles; Android uses optional Qwen2.5-1.5B through llama.cpp subject to device tests. Model-to-task mapping is owner-configurable. At least two concurrent server models are supported when measured capacity permits; exact manifests, concurrency limits and lifecycle tests remain evidence gates. |
| U-04 | Server-side inference runtime and routing | **RUNTIME RESOLVED:** Ollama on the owner-operated server; llama.cpp is the optional Android-local runtime. Model Router is mandatory, Core is provider-neutral, external APIs are disabled by default and silent fallback is prohibited. Exact version/digests, health, resource admission and parallel-load evidence remain open. |
| U-05 | Memory and persistence schema | **AUTHORITY RESOLVED:** PostgreSQL owns server-authoritative source records; SQLite is client-local cache/drafts/settings/outbox; vector indexes are derived and rebuildable. Exact domain schema, migrations, encryption and retention implementation remain open. |
| U-06 | Server-boundary and remaining Bridge/API wire details | **PROTOCOL PRINCIPLES RESOLVED:** versioned Operation Log + tombstones, at-least-once delivery, idempotent receiver processing, durable operation receipt after commit, 90-day idempotency/retry horizon, domain-specific conflicts, anti-resurrection and full-resync. Internet availability and Mother-server reachability are separate; Android local vault/phone functions remain device-local. Remaining details: exact wire schemas/cursors, operation catalogue, retry/dead-letter mechanics, Server Desktop outbox capacity, TLS/enrollment and transaction boundaries. |
| U-07 | Task queue and scheduler | Define durable task/attempt state, concurrency, cancellation, restart recovery, resource budgets and single-agent Stage 1 acceptance. |
| U-08 | Database encryption and key lifecycle | **OWNERSHIP RESOLVED:** Android credential vault is device-local and owner-only, protected by Android Keystore and full-database encryption target; raw secrets never enter models/logs/sync. Server secrets use scoped adapters and protected server storage. Exact key generation, recovery, rotation, compromise and encrypted-export procedures remain implementation gates. |
| U-09 | Backup/restore in server-hosted topology | **TARGETS RESOLVED:** initial RPO ≤24 hours and RTO ≤8 hours for the owner-operated server. Backup targets, integrity manifests, key separation and restore drills remain implementation/evidence gates; local Android vault export remains owner-initiated and separately encrypted. |
| U-10 | Licensing and dependency pins | Verify exact versions, upstream sources, transitive licenses, SBOM and platform support before release. |
| U-11 | CI/architecture enforcement | **BASELINE IMPLEMENTED IN PR #151:** architecture checks run for contract-only changes; contract validation enforces Idempotency-Key on every mutating v2 operation; owner-decision regression tests are added. Required branch-protection status and full release evidence remain separate checks. |
| U-12 | Server administration privilege boundary | Define which operations are available in Server Desktop, step-up authentication, audit, and which remain server-enforced; do not use UI hiding as authorization. |

## 8. P0.1 correction execution order

The 2026-12-06 owner-approved architecture reconciliation is one cohesive change across existing canonical ADRs, contracts and supporting specifications; it creates no redundant architecture documents. Remaining P0.1 corrections are separate only where they represent independent implementation tasks:

1. **P0.1-A — Canonical baseline:** this document; establishes precedence, topology and contradiction register.
2. **P0.1-B — Product topology:** correct `PRODUCT_TOPOLOGY.md` and reconcile product names/roles.
3. **P0.1-C — Scope freeze:** correct `PRODUCT_SCOPE_FREEZE.md` without reopening the RRS freeze.
4. **P0.1-D — Server Desktop specification:** correct `GLAFIRA_MOTHER_DESKTOP.md` to describe the Stage 1 client, not a local Core host.
5. **P0.1-E — Android/backend boundary:** correct `ANDROID_BACKEND_BOUNDARY.md`.
6. **P0.1-F — Hybrid architecture proposal:** mark the older topology historical and align future options with ADR-0007.
7. **P0.1-G — Local-first sync semantics:** explicitly retire old endpoint authority assumptions and define a server-authoritative protocol specification.
8. **P0.1-H — ADR-0008 hosting sections:** retain privacy/backup rules; supersede only local-hosting/sidecar lifecycle.
9. **P0.1-I — ADR-0009 status:** record partial supersession and map retained requirements.
10. **P0.1-J — ADR-0003 naming clarification:** preserve platform decision; clarify Server Desktop vs later ordinary Desktop.
11. **P0.1-K — Owner Decision Queue:** close topology choice as resolved and keep implementation details open.


12. **P0.1-L — Cross-product contracts:** remove stale two-local-Core test-profile override.
13. **P0.1-M — Task queue:** align durable task authority and storage with server Mother.
14. **P0.1-N — Repository layout:** align package responsibilities with Android/Server Desktop clients and server runtime.
15. **P0.1-O — ADR-0005:** classify the former local-Core topology, Mother Desktop journal location and laptop-offline authority as historical; preserve the Android-only 1 MiB outbox policy and 90-day server journal retention mapping.
16. **P0.1-P — Android local AI runtime:** retain bounded llama.cpp inference without a local Mother fallback.
17. **P0.1-Q — Dependency management:** align profiles, SBOM and sidecar gates with server topology.
18. **P0.1-R — ADR-0006:** reconcile delivery sequence, network modes, memory and acceptance sections.
19. **P0.1-S — ADR-0001:** clarify Stage 1 client set and server/client stack boundary.
20. **P0.1-T — ADR-0002:** clarify offline client behavior and remove local Core sidecar reference.
21. **P0.1-U — ADR index:** update ADR-0005/0009 status descriptions.
22. **P0.1-V — ADR-0004:** clarify owner isolation enforcement and hosting distinction.

23. **P0.1-W — ADR-0007:** align Server Desktop terminology, Windows client packaging and historical sidecar lifecycle sections with server-hosted Mother.

24. **P0.1-X — Framework evaluation:** align memory/retrieval evaluation with server authority and limit SQLite to permitted client-local data.
25. **P0.1-Y — Status register:** reconcile root `STATUS.md` product sequencing and WS12 deployment scope with the controlling ADRs.
26. **P0.1-Z — Dependency glue pack:** mark local/LAN Mother profiles as historical/deferred for Stage 1 and align client/server dependency boundaries.
27. **P0.1-AA — README:** align public project summary, offline principle and Stage 1 roadmap with the server-hosted topology.
28. **P0.1-AB — Implementation register:** label the 2026-12-04 owner snapshot historical and align current delivery/frontend requirements.

Each correction must cite the controlling ADR section, preserve compatible requirements, state what is superseded, and avoid claiming implementation. After all separate changes, run a cross-document contradiction scan and update the Implementation Register only with verified implementation status.

## 9. Exit criteria for P0.1

P0.1 is complete only when:

- All Stage 1 documents name the same two applications and the same server-hosted Mother boundary.
- No active Stage 1 document requires a local Mother Core sidecar or independent authoritative Core inside Android/Server Desktop.
- Server outage behavior does not silently transfer authority to a client.
- Server deployment details that remain undecided are explicitly marked open rather than guessed.
- ADR history is preserved and superseded text is labelled, not erased.
- RRS and WS13–WS16 remain frozen until v1.0.
- Cross-document references and architecture checks agree with the canonical baseline.
- No document describes unimplemented components as implemented.

**P0.1 is a documentation consistency gate.** Implementation begins only after the topology-dependent contracts and deployment gaps needed for the first vertical slice have been specified and accepted.

## 10. P0.1 correction PR tracking

The initial correction inventory contained 28 separate work units; residual contradictions discovered during the final cross-document scan are tracked as follow-up C-items. This table is reconciled to the repository state as of 2026-12-05: merged items are marked Merged; #112 includes the related repository-layout correction discovered during review; PR #131 was the canonical-baseline remediation PR and is not a separate P0.1 work unit. CI results are time-sensitive and must be rechecked on each exact current head SHA immediately before merge; a successful run validates automated gates but does not approve architecture.

| Work unit | Document | PR | State |
|---|---|---:|---|
| P0.1-A | Canonical baseline | [#109](https://github.com/micronizationlab/glafira-open-source/pull/109) | Merged (`5d5eb9f`) |
| P0.1-B | PRODUCT_TOPOLOGY.md | [#108](https://github.com/micronizationlab/glafira-open-source/pull/108) | Merged |
| P0.1-C | PRODUCT_SCOPE_FREEZE.md | [#107](https://github.com/micronizationlab/glafira-open-source/pull/107) | Merged |
| P0.1-D | GLAFIRA_MOTHER_DESKTOP.md | [#110](https://github.com/micronizationlab/glafira-open-source/pull/110) | Merged |
| P0.1-E | ANDROID_BACKEND_BOUNDARY.md | [#111](https://github.com/micronizationlab/glafira-open-source/pull/111) | Merged |
| P0.1-F | PHONE_SERVER_HYBRID_ARCHITECTURE.md + REPOSITORY_LAYOUT.md | [#112](https://github.com/micronizationlab/glafira-open-source/pull/112) | Merged |
| P0.1-G | LOCAL_FIRST_SYNC_SEMANTICS.md | [#113](https://github.com/micronizationlab/glafira-open-source/pull/113) | Merged |
| P0.1-H | ADR-0008 hosting/runtime sections | [#114](https://github.com/micronizationlab/glafira-open-source/pull/114) | Merged |
| P0.1-I | ADR-0009 topology status | [#115](https://github.com/micronizationlab/glafira-open-source/pull/115) | Merged |
| P0.1-J | ADR-0003 platform/naming clarification | [#116](https://github.com/micronizationlab/glafira-open-source/pull/116) | Merged |
| P0.1-K | OWNER_DECISION_QUEUE.md | [#117](https://github.com/micronizationlab/glafira-open-source/pull/117) | Merged |

| P0.1-L | CROSS_PRODUCT_CONTRACTS.md | [#118](https://github.com/micronizationlab/glafira-open-source/pull/118) | Merged |
| P0.1-M | TASK_QUEUE_CONTRACT.md | [#119](https://github.com/micronizationlab/glafira-open-source/pull/119) | Merged |
| P0.1-N | REPOSITORY_LAYOUT.md | [#120](https://github.com/micronizationlab/glafira-open-source/pull/120) | Merged — follow-up cleanup in #112 |
| P0.1-O | ADR-0005 historical status | [#121](https://github.com/micronizationlab/glafira-open-source/pull/121) | Merged |
| P0.1-P | LOCAL_AI_RUNTIME_V0_1_PLAN.md | [#122](https://github.com/micronizationlab/glafira-open-source/pull/122) | Merged |
| P0.1-Q | DEPENDENCY_MANAGEMENT.md + CI dependency isolation gate | [#123](https://github.com/micronizationlab/glafira-open-source/pull/123) | Merged |
| P0.1-R | ADR-0006 Stage 1 clarification | [#124](https://github.com/micronizationlab/glafira-open-source/pull/124) | Merged |
| P0.1-S | ADR-0001 stack/topology | [#125](https://github.com/micronizationlab/glafira-open-source/pull/125) | Merged |
| P0.1-T | ADR-0002 client boundary | [#126](https://github.com/micronizationlab/glafira-open-source/pull/126) | Merged |
| P0.1-U | ADR index | [#127](https://github.com/micronizationlab/glafira-open-source/pull/127) | Merged |
| P0.1-V | ADR-0004 owner isolation | [#128](https://github.com/micronizationlab/glafira-open-source/pull/128) | Merged |
| P0.1-W | ADR-0007 client/runtime wording | [#129](https://github.com/micronizationlab/glafira-open-source/pull/129) | Merged |
| P0.1-X | FRAMEWORK_EVALUATION_PLAN.md memory boundary | [#130](https://github.com/micronizationlab/glafira-open-source/pull/130) | Merged |
| P0.1-Y | Root STATUS.md delivery/deployment register | [#132](https://github.com/micronizationlab/glafira-open-source/pull/132) | Merged | 
| P0.1-Z | GLUE_PACK_MVP.md dependency profiles | [#133](https://github.com/micronizationlab/glafira-open-source/pull/133) + follow-up [#142](https://github.com/micronizationlab/glafira-open-source/pull/142) | Merged; residual client/server memory, SQLite and backup boundaries reconciled | 
| P0.1-AA | README.md Stage 1 product and offline boundary + canonical C-13 tracking | [#140](https://github.com/micronizationlab/glafira-open-source/pull/140) | Merged | 
| P0.1-AB | IMPLEMENTATION_REGISTER.md historical/current boundary + canonical C-14 tracking | [#141](https://github.com/micronizationlab/glafira-open-source/pull/141) | Merged |
| Follow-up C-15 | WS07 Bridge README Stage 1 authority + stale ADR/sync cross-references | [#143](https://github.com/micronizationlab/glafira-open-source/pull/143) | Merged |
| Follow-up C-16 | Architecture audit dated clarifications — explicit Stage 1 supersession notes | [#144](https://github.com/micronizationlab/glafira-open-source/pull/144) | Merged |
| Follow-up C-17 | MASTER_ROADMAP Stage 1 delivery sequence and historical local-profile cleanup | [#145](https://github.com/micronizationlab/glafira-open-source/pull/145) | Merged |

PR #106 was closed without merge because it combined the canonical baseline with a second document change; it was replaced by the single-file PR #109.

**P0.1 Stage 1 topology documentation-consistency scan — completed 2026-12-05.** A targeted cross-document scan covered all 112 Markdown files in the repository. C-01–C-17 corrections are merged; the scan found no further unmarked active statements that reinstate the superseded two-local-Core Stage 1 topology. Historical audit and ADR material remains preserved with explicit supersession labels.

This closes the documentation-consistency work only. **Implementation readiness remains open:** topology-dependent contracts and first-vertical-slice deployment details must still be specified and accepted before implementation. In particular, exact API/wire schemas and authentication/session behavior, server hosting/hardware/supervisor, immutable model manifests/capacity, per-domain offline-write rules and verified backup/restore remain separate evidence/decision gates. Do not interpret this documentation milestone as implementation evidence or authorization. Owner-reserved paths still require exact-head `/owner-approve <SHA>` attestation; critical human-approval categories remain reserved for explicit owner approval.
