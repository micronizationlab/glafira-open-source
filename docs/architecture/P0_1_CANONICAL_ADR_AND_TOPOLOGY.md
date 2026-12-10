# P0.1 — Canonical ADR and Stage 1 topology baseline

- **Status:** current reconciliation baseline; ADR-0010–ADR-0016 control Stage 1
- **Updated:** 2026-12-08
- **Purpose:** provide one concise, unambiguous reading of the accepted Stage 1 decisions and preserve the earlier audit record without treating superseded topology as current.
- **Normative sources:** [ADR index](adr/README.md), [ADR-0010](adr/0010-stage1-authority-model.md) and [ADR-0015 — Stage 2 migration boundary](adr/0015-temporary-component-policy.md).

> **Supersession notice:** this document was originally prepared for the 2026-12-05 server-hosted Stage 1 proposal. The owner accepted ADR-0010–ADR-0016 on 2026-12-06. Those later ADRs supersede every conflicting Stage 1 statement below about a server-hosted Mother Core, PostgreSQL, Redis, Ollama, server-side authority or server outage behavior. The historical audit snapshot is retained only for traceability and is not implementation authority.

## 1. Current Stage 1 executive result

Stage 1 is a local Windows + Android integration test build:

- **Windows Server Desktop:** Tauri 2 + React/TypeScript presentation shell.
- **Windows Core Lite:** separate Python 3.12 / FastAPI process hosted on the same Windows computer.
- **SQLite:** durable shared-data store owned exclusively by Core Lite; Core Lite is the sole Stage 1 shared-data authority.
- **Android:** authenticated client with explicitly device-local state and a bounded durable operation outbox.
- **Bridge:** authenticated Android-to-Core Lite transport boundary. It remains loopback-only until the complete ADR-0013 pairing, TLS/pinning and authorization requirements are implemented and verified.

No separate server, rented infrastructure, PostgreSQL, Redis/Valkey, Docker, Ollama, LLM or paid service is required for Stage 1. Core Lite must operate deterministically without a model.

Core Lite is intentionally temporary. Stage 2 migrates persistence and identity/transport adapters to full Mother Core with PostgreSQL; Redis/Valkey may be ephemeral coordination only. Stage 2 server inference and Qwen/Ollama profiles are not Stage 1 dependencies.

## 2. Authority and precedence

1. **ADR-0010–ADR-0016** are the controlling owner-accepted Stage 1 decisions. They define Windows Core Lite authority, SQLite storage, offline synchronization, device pairing/session security, Model Router behavior, temporary component boundaries and owner-authentication cryptography.
2. **ADR-0001–ADR-0009** remain valid only where compatible with ADR-0010–ADR-0016. Their conflicting server-hosted Stage 1 and PostgreSQL/Ollama passages are historical; preserve them as decision history rather than deleting them.
3. ADR-0012 controls durable operation semantics: stable IDs/idempotency, at-least-once delivery, durable ACK after commit, tombstones, domain-specific conflict rules, 90-day retry/idempotency horizon, Android's configurable 1 MiB outbox limit and visible queue-full/quarantine behavior.
4. ADR-0013 controls the trust chain: Owner → Device → Session → Permission → Operation; LAN presence alone never grants trust.
5. ADR-0014 requires a provider-independent Model Router. Stage 1 works with zero LLM adapters; optional local inference is separately gated.
6. ADR-0015 defines Core Lite/SQLite/local identity as temporary Stage 1 adapters and PostgreSQL/full Mother Core as Stage 2.
7. Implementation status comes from executable evidence and the Implementation Register, not from an accepted ADR or architecture document.

A later ADR supersedes only conflicting details; compatible security, privacy, protocol and recovery constraints remain in force.

## 3. Canonical Stage 1 topology

```text
Windows computer
┌────────────────────────────────────────────────────────────┐
│ GLAFIRA Server Desktop                                     │
│ Tauri 2 + React/TypeScript                                 │
│   └── supervises separate Core Lite process                │
│                                                            │
│ Python 3.12 / FastAPI Core Lite                             │
│   ├── shared domain logic and policy                       │
│   ├── owner/device/session authority                       │
│   ├── durable task and operation journal                   │
│   └── SQLite (sole shared-data authority)                  │
└───────────────────────────┬────────────────────────────────┘
                            │ authenticated Bridge (when ready)
                            │
                    ┌───────▼────────┐
                    │ GLAFIRA Android│
                    │ authenticated  │
                    │ client + local │
                    │ durable outbox │
                    └────────────────┘

Stage 2: replace Core Lite/SQLite/local identity adapters with
full Mother Core/PostgreSQL and central identity. Tauri remains
a client shell; Stage 2 is not required for Stage 1 testing.
```

### 3.1 Authority and outage semantics

- Core Lite is authoritative for shared projects, shared memory, shared task lifecycle, device enrollment, permissions, accepted operations and durable receipts.
- Android owns only its owner-only local credential vault, local settings, private notes/drafts and explicitly device-local state.
- The Android outbox retains operations until their individual durable ACK is verified. Queue-full is explicit; rejected operations are kept in durable visible quarantine, not silently discarded.
- During Windows/Core Lite outage, Android may continue permitted device-local work and optional explicitly local inference. Shared operations remain pending; Android never becomes shared authority.
- Desktop UI may show Core Lite stopped/degraded state but cannot claim that a shared operation completed without Core Lite's durable result.
- Reconnect revalidates identity/session/permissions and reconciles using stable operation IDs, idempotency, durable ACKs, tombstones and domain-specific conflict rules. No generic last-write-wins.

### 3.2 Security and model boundaries

- Core Lite's listener remains loopback-only until ADR-0013 pairing, TLS/pinning, scoped sessions and LAN authorization are complete.
- Android device identity uses a random installation ID and Ed25519 key pair; private key remains in Android Keystore.
- Secrets, credentials, private keys and recovery material never enter operation payloads, logs or model context.
- Model Router is mandatory, but Stage 1 must work without any model. No silent cloud fallback or automatic model download.
- Stage 2 server models and PostgreSQL do not change Stage 1 authority semantics.

## 4. Current ADR register

| ADR | Current controlling decision | Stage |
|---|---|---|
| [0010](adr/0010-stage1-authority-model.md) | Windows Core Lite owns shared Stage 1 authority; Android is authenticated client | Stage 1 |
| [0011](adr/0011-core-lite-profile.md) | Tauri shell + Python Core Lite + SQLite | Stage 1 |
| [0012](adr/0012-offline-sync-protocol.md) | Durable operation log, idempotency, ACK, tombstones, 1 MiB Android outbox | Stage 1 |
| [0013](adr/0013-device-pairing-and-session-model.md) | QR pairing, Ed25519 device identity, TLS/pinning and scoped sessions | Stage 1 |
| [0014](adr/0014-model-router-boundary.md) | Mandatory provider-independent Model Router; zero adapters is valid | Stage 1 |
| [0015](adr/0015-temporary-component-policy.md) | Core Lite/SQLite are temporary; full Mother Core/PostgreSQL are Stage 2 | Stage 1 → 2 |
| [0016](adr/0016-stage1-owner-authentication-cryptography.md) | Argon2id and Ed25519 verification dependencies for Core Lite | Stage 1; security merge gate remains |

## 5. Current exit criteria

P0.1 topology reconciliation is complete when:

- Every active Stage 1 summary describes Windows Server Desktop + Python Core Lite + SQLite + authenticated Android client.
- No active Stage 1 instruction requires server-hosted Mother Core, PostgreSQL, Redis/Valkey, Ollama or rented infrastructure.
- Core Lite remains the only shared Stage 1 authority; Android's local state/outbox never becomes authority.
- Stage 2 Mother Core/PostgreSQL migration is explicit and does not leak into Stage 1 dependencies.
- ADR-0001–0009 historical decisions are preserved and clearly subordinated where superseded.
- WS13–WS16 remain frozen until v1.0.
- No document describes unimplemented pairing, Bridge, outbox, backup or model behavior as implemented.

## Historical audit snapshot (2026-12-05; non-normative)

The following rows preserve the original audit findings and record their current disposition against the 2026-12-06 owner-approved Stage 1 baseline. The owner requested one complete decision round followed by one cohesive implementation; PR #151 reconciles the existing canonical files without creating duplicate architecture documents. Treat the original conflicting statements as historical evidence, not active requirements.

| ID | Exact document / location | Original conflicting statement (historical) | Current disposition |
|---|---|---|---|
| C-01 | `docs/architecture/PRODUCT_TOPOLOGY.md`, opening “Current Android + Mother Desktop test-profile override” | Says Stage 1 has Android + Mother Desktop, each with a local Core/SQLite, and Server is only a future profile. Later sections repeat that Mother Desktop is the local coordination endpoint. | Resolved in PR #151: PRODUCT_TOPOLOGY assigns Android's owner-only vault, settings and phone-operation state to its device-local domain; shared server authority remains with Mother.
| C-02 | `docs/architecture/PRODUCT_SCOPE_FREEZE.md`, “Delivery order” and “Active first-stage scope” | Defines Stage 1 as Android + Mother Desktop with local Core/SQLite on each and no server requirement. | Resolved in PR #151: PRODUCT_SCOPE_FREEZE includes the owner-only local vault and permitted phone capabilities while preserving server authority and the RRS/WS13–WS16 freeze.
| C-03 | `docs/architecture/GLAFIRA_MOTHER_DESKTOP.md`, owner-approved banner and sections 1, 3.1, 3.2 | Top banner says server-hosted Mother, but the body calls Mother Desktop the app containing local Core sidecar, says each endpoint has local Core/SQLite, describes loopback communication, local/server switching and laptop-offline local authority. | Resolved in the current GLAFIRA Server Desktop specification: it is a client, not a Core host; no local Core sidecar or Tauri supervision of Mother is permitted.
| C-04 | `docs/architecture/ANDROID_BACKEND_BOUNDARY.md`, top “Current test profile” and sections 1, 2, 5 | Says two apps each have local Core/runtime and SQLite; Mother Desktop owns shared sync authority; local desktop sidecar is a valid endpoint. | Resolved in PR #151: Android is an authenticated Mother client and retains approved local vault/settings/phone capabilities during both server-outage states.
| C-05 | `docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md`, title/status and sections 1, 5, 6 | Treats the server as a future optional tier and describes the current two-app pair as phone + Mother Desktop local Core. | Resolved in PR #151: the owner's own computer is the initial server; model identities, three connectivity states and RPO/RTO targets are explicit. Remaining host/model details are evidence gates.
| C-06 | `docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md`, authority and retry semantics | Earlier model assigned a local Mother Desktop endpoint and local synchronization authority. | Resolved in PR #151: server authority, device-local domains, durable operation receipts and the 90-day idempotency/retry horizon are explicit. Exact wire schemas/cursors and implementation details remain open.
| C-07 | `docs/architecture/adr/0008-privacy-backup-remote-access-and-contribution-governance.md`, sections 47–48 | Earlier text described Mother Desktop/local Core as the initial host. | Resolved in PR #151: the owner's own computer is the initial server node; no rented server is required. RPO/RTO targets are approved; restore and key-recovery evidence remains open.
| C-08 | `docs/architecture/adr/0009-mother-desktop-sync-encryption-decisions.md` and incorporated section in ADR-0007 | ADR-0009 specifies loopback HTTP and Tauri-supervised Windows local Core sidecar; ADR-0007 now explicitly supersedes those details for Stage 1. | Resolved by ADR-0009 and ADR-0007: loopback-only Core connection and Tauri-supervised local sidecar are superseded; client/server operation-log, ACK, encryption and worker-isolation requirements remain.
| C-09 | `docs/architecture/adr/0003-first-release-platform-and-core-bridge-boundaries.md`, platform naming in section 1 and alternatives | Calls the Windows deliverable “GLAFIRA Desktop”, while the later owner decision makes the Stage 1 Windows client “GLAFIRA Server Desktop” and ordinary Desktop a later profile. | Resolved in PR #151: ADR-0003 records the owner's computer as initial server host and preserves Android + Server Desktop as Stage 1 clients.
| C-10 | `docs/architecture/OWNER_DECISION_QUEUE.md`, entries for topology, Mother host, Core deployment and sync | Earlier decision questions/answers may still present local Mother Desktop and server-hosted Mother as unresolved alternatives. | Resolved in the owner decision queue: server topology and Qwen model set are approved; only actual host OS/hardware and deployment evidence remain open.
| C-11 | `STATUS.md`, Selected MVP baseline, Workstream register and v0.1 delivery order | Active status register still says Android first, Desktop later, and WS12 is local/self-hosted deployment; its product sequence and deployment scope conflict with the accepted Stage 1 Android + Server Desktop clients of server-hosted Mother. | Resolved in PR #151: STATUS records the owner's computer as initial server and approved Android local capabilities; implementation and restore evidence remain explicitly unverified.
| C-12 | `docs/dependencies/GLUE_PACK_MVP.md`, profiles and Mother Desktop boundary | Dependency register still treats Mother Local and Mother LAN as active required profiles and assigns the local sidecar and local SQLite authority to Mother Desktop; residual rows also describe SQLite memory authority, local Mother backup and local/self-hosted inference. | Resolved by [PR #142](https://github.com/micronizationlab/glafira-open-source/pull/142): local/LAN Mother profiles are historical/deferred for Stage 1; PostgreSQL is the server-authoritative memory/task store; SQLite is restricted to explicitly permitted client-local data; Mother Local backup and local task/memory authority are not Stage 1 deliverables. |
| C-13 | `README.md`, product summary, offline principle and Stage 1 roadmap | The former README described the Stage 1 pair as Android + Mother Desktop and treated the phone-first/local-authority proposal as current. | Resolved by [PR #140](https://github.com/micronizationlab/glafira-open-source/pull/140): README now identifies Android + Server Desktop as clients of server-authoritative Mother, Bridge/API as transport only, and the earlier phone-first proposal as historical. |
| C-14 | `docs/IMPLEMENTATION_REGISTER.md`, consolidated owner decisions and compatible implementation refinements | The former register mixed the 2026-12-04 local topology with current Stage 1 delivery order and did not distinguish implementation prerequisites from client delivery. | Resolved by [PR #141](https://github.com/micronizationlab/glafira-open-source/pull/141): the old snapshot is historical, Stage 1 clients are Android + Server Desktop, local Core remains separate groundwork, and delivery order follows ADR-0006. U-03 settles the server model identities; task-to-model routing, immutable manifest pins, capacity and lifecycle evidence remain open. |
| C-15 | `07-device-bridge-network/README.md`, current profile section; cross-references in ADR-0005/0007 and `LOCAL_FIRST_SYNC_SEMANTICS.md` | Before PR #143, the workstream README presented Android + Mother Desktop with two local Core/SQLite authorities, Mother Desktop conflict preference and local journal storage as current; supporting ADR/reference lines also described ADR-0005 as normative for that local profile or said the #113/Bridge README update was pending. | Resolved by [PR #143](https://github.com/micronizationlab/glafira-open-source/pull/143): the active profile now describes Android + Server Desktop as authenticated clients of server-hosted Mother; the former two-local-Core arrangement remains historical; the Android-only 1 MiB outbox, server-owned 90-day journal, durable per-event ACK/idempotency and stale cross-references are aligned. |
| C-16 | `docs/architecture/ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md` and `ARCHITECTURE_AUDIT_02_OWNER_REQUIREMENTS_INTEGRATION.md`, dated 2026-12-04 clarification sections | Both audit documents still contain end sections that describe Android + Mother Desktop with two local Core/SQLite authorities, laptop-offline operation, Mother Desktop conflict preference and the server as future optional; the wording is not normative but is not labelled superseded by the 2026-12-05 owner decision. | Resolved by [PR #144](https://github.com/micronizationlab/glafira-open-source/pull/144): preserve the original audit findings and clarification text, add explicit dated supersession notes, and state that the old local profile is historical audit evidence only; Stage 1 is Android + Server Desktop clients of server-hosted Mother. |
| C-17 | `MASTER_ROADMAP.md`, current delivery sequence, optimization path, hybrid track, product sequence and dated 2026-12-04 scope blocks | Roadmap still presents Stage 1 as Android + Mother Desktop with two local cores, treats server pairing as optional, delays the Mother Core until after Android/Desktop, and retains old local authority as current acceptance language. | Resolved by [PR #145](https://github.com/micronizationlab/glafira-open-source/pull/145): current roadmap now follows ADR-0006/0007; server-hosted Mother is the Stage 1 authority, Android + Server Desktop are clients, Android-local inference remains a bounded client capability, and the 2026-12-04 local topology is explicitly historical. |



**Correction status:** C-01–C-11 are reconciled in the current canonical documents and PR #151 (pending merge). C-12–C-17 were resolved by the previously linked PRs. Remaining implementation/evidence gates are listed in U-01–U-12.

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

## Historical open-item register — 2026-12-05 snapshot (non-normative)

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

## Historical correction plan — 2026-12-05 snapshot (non-normative)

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

## Historical exit criteria — 2026-12-05 snapshot (superseded)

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

## Historical correction PR tracking — 2026-12-05 snapshot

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
