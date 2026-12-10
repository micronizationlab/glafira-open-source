# Full Architecture Audit — 2026-12-03

**Baseline:** main at 9085b054c5eff206e016654f2046b9b62df64812 (2026-12-03 21:48:30 UTC)  
**Audit type:** repository-grounded architecture and delivery audit  
**Status:** findings and recommendations; owner approval required for all material technology, product, legal and economic decisions  
**Scope:** five product groups, WS00–WS16, contracts, technology alternatives, resource/performance strategy, local/server inference, security, cost, simplification and delivery dependencies.

## 1. Executive conclusion

The repository is currently a **documentation and governance foundation**, not an executable GLAFIRA product. The audited main tree contains workstream and architecture documents, two GitHub Actions workflows, three Python validation scripts and no Android/iOS/Windows/Mother/Agent application source, build manifests, deployable server, integration test suite or performance benchmark harness. This is not a criticism of the research stage; it is the most important boundary for interpreting the audit.

The main architectural direction is sound where it recommends a local-first modular monolith, typed contracts, replaceable adapters, deterministic authorization, explicit offline states, separation of synchronization from backup, and owner-approved ADRs. The primary risks are now **incomplete product topology, overlapping ownership, too many speculative capabilities before a vertical slice, and missing measurable acceptance baselines**.

### Overall assessment

| Area | Assessment | Audit conclusion |
|---|---|---|
| Product boundaries | High risk | Five product groups are not consistently represented in all master documents; GLAFIRA Agent is missing from the hybrid product-family section |
| WS00–WS16 decomposition | Medium–High | Broad coverage exists, but cross-product ownership, canonical contracts and dependency ordering are incomplete |
| Runtime implementation | Critical gap | No executable product source or build manifests exist in the audited tree |
| Security architecture | High | Good principles, but no product-specific threat models, executable policy tests, key lifecycle proof or agent isolation implementation |
| Performance/energy | High | Requirements are named, but there are no measured baselines or benchmark harnesses |
| AI/model strategy | Medium–High | Candidate tiers are described, but device profiles, model evaluation corpus and routing thresholds are not fixed |
| Data/backup/recovery | High | Sound separation in principle; no tested backup/restore implementation or recovery drill |
| Technology selection | Medium | Candidate catalogues are useful, but candidates are not decisions; exact version/license/platform evidence remains outstanding |
| Cost/autonomy | Medium | Free-first, self-hosted and optional cloud direction is viable; no operating-cost model or server sizing evidence exists |
| Delivery plan | High | Roadmap needs product-level milestones, dependency gates, accountable owners and end-to-end acceptance tests |

**Recommendation:** do not expand the initial scope into microservices or a broad agent ecosystem yet. First freeze the five-product boundary and shared contracts, then deliver one end-to-end local-first vertical slice. Add the optional Mother and Agent execution tier only after pairing, authorization, task lifecycle, recovery and resource controls are demonstrably correct.

## 2. Baseline and evidence

### 2.1 Exact starting point

- Repository: micronizationlab/glafira-open-source
- Default branch: main
- Audited commit: 9085b054c5eff206e016654f2046b9b62df64812
- Commit time: 2026-12-03 21:48:30 UTC
- The recursive Git tree was complete (not truncated).
- PR #15 had merged into this baseline.

### 2.2 What is present

- WS00–WS12 README directories.
- WS13 External Kadrovik, WS14 Internal Kadrovik, WS15 Token Economy and WS16 B2B Campaign architecture documents.
- Master architecture, roadmap, audit plan, WBS, component catalogue, framework evaluation plan, repository layout, owner decision queue and hybrid phone/server proposal.
- Dependency and design-asset ledgers, design token scaffold and schema.
- GitHub Actions for license/provenance structure and design-token/accessibility checks.
- Scripts for license/provenance structure, design-token structure and declared color contrast.

### 2.3 What is absent

- Android, iOS, Windows Desktop, Mother Console, Mother server and GLAFIRA Agent source projects.
- Build manifests, lockfiles, platform build pipelines, signed release artifacts and deployment recipes.
- Runtime API schemas, generated clients, database migrations and production persistence.
- Unit/integration/system/end-to-end test suites for product behavior.
- Model benchmark datasets, benchmark scripts and recorded RAM/startup/latency/battery results.
- Agent sandbox, device enrollment/revocation implementation, update/rollback implementation and restore verification.
- Production SBOMs. Current license workflow validates ledgers and any SBOMs it finds; it does not prove that a not-yet-built application has a complete transitive SBOM.

Therefore no claim is made that application runtime performance, security, backup integrity, model quality or product behavior has passed. These require implementation and executable evidence.

### 2.4 CI evidence and limitation

The two latest PR-head workflows for SHA 59ebb85e98695d9bbadf225d1a0d8065ed1e68af completed successfully: Accessibility Token Checks and License and Provenance Check. The merge commit itself is 9085b054c5eff206e016654f2046b9b62df64812; the GitHub Actions listing inspected for this audit did not show a completed run for that merge SHA. The passing PR-head checks are useful evidence for those two narrow validators, not proof of product accessibility, runtime licensing or application correctness.

### 2.5 Documentation consistency issue

The file ARCHITECTURE_PROPOSALS_RESEARCH_2026-12-04.md is dated 2026-12-04, later than this audit baseline date (2026-12-03). Confirm whether the date is intentional, a timezone/date convention, or a document naming error. Do not use it as evidence that a later audit has already occurred.

## 3. Canonical five-product model

For this audit, Android and iOS are one product group, GLAFIRA Mobile, with separate platform deliverables. The five product groups are:

1. **GLAFIRA Mobile — Android and iOS.** Personal user client, local-first interaction, private local memory, local model where viable, voice, device permissions, offline queue and approval UI.
2. **GLAFIRA Desktop — Windows user application.** Full end-user desktop client, local capabilities and user workflows. It is not an administrator console.
3. **GLAFIRA Mother — server platform.** Optional owner-controlled coordination and compute tier. Owns shared server-side task execution and authoritative services assigned by domain contracts. It is not a Windows GUI.
4. **GLAFIRA Mother Console — Windows administration application.** Privileged operator client for configuring, monitoring, backing up, updating and administering Mother. It has a separate admin identity, app identity, installer/update channel and audit boundary.
5. **GLAFIRA Agent — installable node runtime.** Runs on a server, desktop or other approved node. Executes only explicitly authorized, bounded tasks on that node, reports health/capabilities and can be paused, updated or revoked. It is not Mother and is not Mother Console.

### 3.1 Required interactions

- Mobile and Desktop are peer user clients; they may operate locally while Mother is offline.
- Mother is an optional server escalation and coordination tier, not a mandatory dependency for ordinary local assistance.
- Mother Console administers Mother using a privileged control plane; ordinary Desktop sessions must never inherit Mother administration rights.
- Agent establishes a device/node identity with Mother, receives a scoped task manifest, enforces local consent and resource limits, executes in an isolated workspace and returns a signed result.
- Mother schedules and records task state; Agent executes. Agent does not own global task truth, user identity, permissions or ledger balances.
- Agent must be able to operate in a restricted or disconnected state without accepting new privileged work; queued work must expire or be reconciled safely.
- Mother Console must not expose private user prompts or memory by default. Administrative telemetry is content-minimized.
- Mobile/Desktop can inspect, approve, pause or revoke Agent participation according to policy; they do not directly issue arbitrary shell commands.

### 3.2 Product topology correction required

The hybrid architecture document's product-family section currently describes four roles and omits Agent. The master architecture and WS09 mention a Windows Agent but do not define the full five-product family consistently. The repository layout includes a proposed Windows Agent directory but has no Mother Console application boundary or explicit cross-platform/server Agent packaging boundary.

**Required correction:** make one canonical product-topology document the source of truth and link it from MASTER_ARCHITECTURE, PHONE_SERVER_HYBRID_ARCHITECTURE, REPOSITORY_LAYOUT, MASTER_ROADMAP and SUBPROJECTS. Define Agent as a product/runtime that may have Windows, Linux and other explicitly supported builds; do not imply that a Windows-only agent is automatically a server-installable agent.

## 4. WS00–WS16 responsibility map

The table identifies the recommended primary owner product and supporting products. A workstream is a responsibility boundary, not automatically a separately deployed service.

| Workstream | Primary product owner | Supporting products | Canonical responsibility and boundary |
|---|---|---|---|
| WS00 Governance | Shared project | All five | Architecture rules, ADRs, audits, OSS/license policy, release governance; not runtime business logic |
| WS01 AI Core | Mother | Mobile, Desktop, Agent | Typed planning/orchestration, context policy, agent lifecycle and decision verification; client-side deterministic router remains small |
| WS02 AI Engines | Shared capability layer; execution local or Mother | Mobile, Desktop, Agent | Provider-neutral model interface, local runtime adapters, optional server inference and resource-aware routing |
| WS03 Memory & Knowledge | Mobile/Desktop for personal local data; Mother for explicitly shared/server data | Agent only for scoped task cache | Personal memory stays local by default; shared knowledge has explicit ACL, provenance and retention |
| WS04 Workflow & Tasks | Mother for shared durable jobs; client for local tasks | Mobile, Desktop, Agent, Mother Console | One durable task owner per task domain; planner proposes, workflow engine owns state/retry/cancel/recovery |
| WS05 Integration Hub | Mother for shared connectors; client for local integrations | Mobile, Desktop, Agent, Mother Console | Typed API/tool/plugin contracts; adapters are replaceable; MCP is not authorization |
| WS06 Identity & Security | Shared Core policy; Mother device registry | All five | Identity, pairing, authorization, keys, revocation, execution policy, audit; enforcement at execution point |
| WS07 Device Bridge & Network | Mother transport/control plane | Mobile, Desktop, Agent, Mother Console | Pairing, LAN/remote connectivity, transport, synchronization; transport never decides permission |
| WS08 Data & Backup | Each data owner; Mother Console operates server backup | Mobile, Desktop, Mother, Mother Console, Agent | Independent backup/restore contracts per data owner; sync is not backup; verify restore |
| WS09 Client Applications & UI | Mobile and Desktop; Mother Console as separate admin UI | Agent has headless status/config surfaces | Distinct app identities and UX; shared domain/UI code only where justified; design tokens are shared |
| WS10 Voice & Multimodal | Mobile for capture and lightweight local processing | Desktop, Mother | Push-to-talk first; local or server transcription/synthesis through replaceable adapters |
| WS11 Observability & Quality | Shared telemetry contracts; each runtime emits local metrics | All five | Privacy-safe logs, health, task quality, performance and tests; no prompt/secret telemetry by default |
| WS12 Deployment & Lifecycle | Per-product release owner; Mother Console manages Mother | All five | Reproducible builds, signed packages, staged rollout, compatibility, rollback and uninstall/data export |
| WS13 External Kadrovik | Mother-hosted isolated service boundary | Desktop/Mobile client; Agent only for separately approved public-source fetch tasks | Purpose-bound OSINT, source provenance, matching, evidence reports, legal/privacy safeguards; no generic worker access to sensitive dossiers |
| WS14 Internal Kadrovik | Mother | Agent, Mobile, Desktop, Mother Console | Opt-in node enrollment, capability registry, task scheduler, signed manifests, verification, reputation and appeals |
| WS15 Token Economy | Mother authoritative ledger | Mobile/Desktop UI; WS13/14/16 service adapters | Single authoritative append-only double-entry ledger; no client/Agent/service writes to balances |
| WS16 B2B Campaigns | Mother-hosted tenant service | Desktop admin/client UI; WS14 and WS15 | Tenant isolation, campaign intake, quotes/reservations, task orchestration, results/webhooks; never schedules nodes directly or mutates ledger |

### 4.1 Single-source-of-truth rules

- User identity and device enrollment: one authoritative identity/device registry.
- Authorization: one deterministic policy boundary, checked at execution; UI state and model confidence are never permission.
- Shared task state: one durable owner per task ID. Client queues are pending commands, not competing completion records.
- Personal memory: owner-controlled local data by default; remote escalation sends task-minimized context only.
- Model provider configuration: one canonical profile/secret reference per scope; UI clients do not maintain divergent provider truth.
- Token balances: WS15 ledger only; projections are read-only and timestamped.
- Agent capabilities: self-reported capability is advisory until verified; no Agent can self-assign privileges or Trust Score.
- Backup: each domain declares what is authoritative and how it is restored; no independent backup component invents a second source of truth.

## 5. Architecture simplification and duplication removal

### 5.1 Recommended baseline

Use a **modular monolith for Mother** plus thin platform clients and a small Agent runtime. Keep modules in one deployable process initially where trust boundaries allow it. Use explicit internal interfaces and events so modules can be split later without forcing a microservice fleet now.

Suggested initial deployables:
- GLAFIRA Mobile Android app.
- GLAFIRA Desktop Windows user app.
- GLAFIRA Mother server process.
- GLAFIRA Mother Console Windows admin app.
- GLAFIRA Agent node process/package.
- Optional local model runtime as a separately managed adapter/process only when needed.

Do not create one service/container/database per WS. WS13–WS16 may have stronger isolation needs, but begin as separately permissioned modules or processes only where the threat model or legal boundary requires it. In particular, WS13 sensitive OSINT, WS14 worker control plane, WS15 ledger and WS16 B2B tenant boundary need explicit data and privilege isolation even if initially deployed together.

### 5.2 Avoid duplicate subsystems

- One shared typed contract package for IDs, task envelopes, status, errors, pagination, versioning and idempotency; generate client bindings rather than manually duplicating DTOs.
- One identity/device registry and policy engine; do not create separate permissions in Desktop, Console and Agent.
- One workflow/task lifecycle contract; do not let WS01 orchestration, WS04 workflow and WS14 scheduler each claim global retries/status.
- One model gateway contract; local runtime, remote provider and Mother inference are adapters, not separate product-level AI APIs.
- One storage abstraction only where it hides a real platform difference; do not build a generic repository framework around every table.
- One audit event schema with domain-specific event types; do not duplicate logs and audit trails in each service.
- One backup contract and platform adapters; do not combine sync and backup or install multiple backup engines without a requirement.
- One design token source; platform outputs are generated, not independently maintained.
- Avoid simultaneous adoption of multiple orchestration frameworks, message brokers, vector databases, API gateways or UI frameworks.

### 5.3 Remove or defer until evidence

Defer microservices, Kubernetes, service mesh, multi-broker eventing, graph database, vector database, distributed inference, always-on voice, multi-agent consensus, public worker marketplace, token sale/transfer and broad B2B automation until a working slice and measured demand exist.

## 6. Technology alternatives and recommended evaluation shortlist

All candidates below remain **unselected**. Exact version, license, maintenance, security and target-platform compatibility must be checked in an ADR before adoption.

| Layer | Candidate A | Candidate B | Candidate C / defer option | Audit direction |
|---|---|---|---|---|
| Mobile UI | Native Android UI + native SwiftUI | Kotlin Multiplatform domain + native UIs | Compose Multiplatform / Flutter | Keep platform-native escape hatch; CMP must pass VoiceOver, TalkBack, Dynamic Type, keyboard and packaging tests |
| Windows Desktop | WinUI 3/.NET | Tauri + web UI | Compose Desktop | Compare startup, memory, installer/update, OS integration, accessibility and maintenance; do not merge user app with admin console |
| Mother server | Kotlin/Ktor or Spring | Go | Python service for AI-heavy adapters | Prefer one primary server runtime; use Python only where model ecosystem justifies process boundary; benchmark packaging and ops |
| Mother Console | WinUI 3/.NET | Tauri | Compose Desktop | Separate privileged client and release identity; use same typed admin API, never shared user session |
| Agent | Go | Rust | .NET Worker Service for Windows-specific integrations | Prefer a small, signed, low-footprint daemon; platform-native privileged adapters remain isolated; no general shell executor |
| Local inference | llama.cpp | platform-native ONNX/sherpa/ML runtimes where task-specific | Deterministic rules/no model | Benchmark actual device/OS/ABI; do not require local LLM for basic app operation |
| Server inference | vLLM for suitable GPU fleet | llama.cpp/Ollama for simpler self-hosted CPU/GPU use | Optional provider API via adapter | One gateway and routing policy; avoid LiteLLM on mobile; cloud remains opt-in |
| Workflow | In-process state machine + durable DB | Temporal for long-running distributed workflows | NATS/RabbitMQ only for demonstrated event load | Start in-process; add Temporal/broker only after durable-workflow requirements are proven |
| Local persistence | SQLite + FTS5 | SQLite + sqlite-vec if measured | Flat files only for export/cache | Start SQLite; vector retrieval is a later measured optimization |
| Server persistence | PostgreSQL | SQLite for single-node pilot | Defer server DB split | Use one database initially; PostgreSQL when concurrency/tenant/query requirements justify it |
| Identity/policy | OS key stores + small deterministic policy module | Casbin/OPA if policy complexity warrants | Native APIs/libsodium adapter | Keep policy small, auditable and testable; avoid deploying Keycloak/OpenBao before actual multi-user/secret-management need |
| Transport | HTTPS REST + WebSocket/SSE | LAN pairing with authenticated channel | WebRTC/libp2p/Headscale only for proven P2P/NAT needs | Keep one transport baseline and versioned contracts |
| Backup | Native encrypted export + Restic/Kopia adapter on desktop/server | Platform-native backup providers | Defer continuous sync where OS forbids it | Restore verification is mandatory; do not assume mobile CLI integration is cheap |
| Voice | whisper.cpp / sherpa-onnx | Vosk | Server STT/TTS optional | Push-to-talk first; engine and model/voice licenses audited separately |
| Observability | Local structured logs + metrics | OpenTelemetry adapters | Prometheus/Grafana only for server scale | No external telemetry by default; no private prompt payloads |
| Deployment | Native installers and signed packages | Containers for Mother/worker services | Ansible/Podman as optional operations tools | Avoid Kubernetes until multi-node operational evidence requires it |

### 6.1 Candidate evaluation gates

For every candidate, record exact upstream URL and immutable version, license text and transitive dependencies, platform support, maintenance/security posture, API stability, memory/startup/CPU/storage/network cost, integration burden, exit path and owner decision. Popularity or presence in OSS_COMPONENT_CATALOG is not acceptance evidence.

## 7. Local and server model strategy

### 7.1 Local model tiers

- **Tier 0 — deterministic path:** commands, settings, task status, permissions, confirmations, routing and structured data validation must work without an LLM.
- **Tier 1 — small local model:** optional quantized model for intent extraction, short summaries and lightweight offline assistance. Load on demand; cap context and KV cache; unload when idle; respect thermal and battery state.
- **Tier 2 — desktop local model:** larger local model where RAM/CPU/GPU permit. Same provider-neutral contract and task policy as mobile.
- **Tier 3 — Mother model:** optional larger model for complex reasoning, coding and approved multi-step jobs. The server model proposes actions; deterministic policy and sandboxed tools execute them.
- **Tier 4 — external provider:** explicit opt-in, task-level data disclosure, context minimization, quota and cost cap. No silent transmission of prompts, memory, credentials or tool payloads.

### 7.2 Model routing rules

Route based on task class, privacy classification, device/server capability, latency target, estimated memory, battery/thermal state, connectivity, quota and user policy. Confidence alone cannot authorize an action. Fallback must distinguish unavailable, timeout/unknown outcome and completed. Do not retry side effects blindly.

### 7.3 Model candidates

- Mobile/Desktop local: evaluate llama.cpp/GGUF and platform-native inference runtimes against the minimum supported device; do not assume a fixed parameter count is suitable.
- Mother self-hosted: evaluate vLLM for GPU throughput and llama.cpp/Ollama for simpler CPU/single-node deployments.
- Cloud: provider-neutral adapter and user-controlled allowlist; credentials remain in OS/server secret stores, never in prompts or client logs.
- Agent: do not run a model in every Agent by default. Agent should primarily execute signed declarative tasks; local inference is an optional capability only when a task needs it and resource limits allow it.

### 7.4 Benchmark matrix

Measure on the weakest supported Android device, representative iPhone, low/mid/high Windows PCs, and at least one CPU-only and one GPU-capable Mother host:
- cold start and warm start; model load/unload time;
- time to first token and total latency (p50/p95);
- peak and steady-state RAM, model file size, storage growth and cache size;
- CPU/GPU utilization, thermal throttling and OOM/crash rate;
- battery drain per fixed task and idle/background drain on mobile;
- network bytes per request and reconnect behavior;
- answer/task accuracy, refusal/clarification correctness and tool-call schema validity;
- server concurrency, queue wait, tokens/sec and cost per completed task.

No numerical performance target is declared until minimum hardware and product SLOs are owner-approved. Record raw device/OS/model/quantization/runtime versions and repeat runs.

## 8. Performance, memory, startup and energy design

### 8.1 Mobile

- App shell and core navigation must start without loading a model.
- Keep model loading asynchronous and on-demand; never block first frame or basic chat UI on model initialization.
- Separate foreground interaction from background sync/backup; use OS-approved schedulers and honor battery/network constraints.
- No always-on microphone or always-on model inference in the first release.
- Use bounded caches, streaming responses, pagination and explicit attachment size limits.
- Defer embeddings/vector indexes and large model downloads until user enables the capability.
- Expose local/server/queued/offline state to the user.

### 8.2 Windows Desktop and Mother Console

- Separate user and admin processes, app identities, privileges, configuration stores and update channels.
- Mother Console should not run permanently elevated; elevate only for explicit operations requiring it.
- Do not keep duplicate model runtimes alive in Desktop and Agent if one controlled local runtime can serve both with separate authorization.
- Measure idle RAM/CPU, cold launch, login-to-ready, update size and recovery after forced termination.

### 8.3 Mother and Agent

- Mother uses bounded worker pools, queue backpressure, per-tenant quotas and admission control.
- Agent has CPU/RAM/disk/network/thermal/time limits per task; task manifest carries expiry, allowed inputs/outputs and cancellation semantics.
- Do not run arbitrary customer code on the host. Use OS-level sandboxing or isolated disposable execution environments where code execution is explicitly allowed.
- Avoid a large always-running observability stack for a single-owner server; local logs and lightweight metrics first.
- Provide graceful shutdown, durable task checkpointing where needed and restart reconciliation.

## 9. Security, privacy and recovery findings

1. Define a product-wide threat model covering mobile theft, compromised Desktop, malicious admin client, compromised Mother, malicious Agent operator, prompt injection, hostile plugin, malicious task input, supply-chain compromise and tenant breakout.
2. Separate owner, ordinary user, Mother administrator, Agent operator and service identities. A device certificate proves possession of a key, not that the device is uncompromised.
3. Keep device key material in Android Keystore, Apple Keychain/Data Protection and Windows DPAPI/CNG; use supported Enclave-backed asymmetric operations only where applicable.
4. Resolve the master-key design using the current research correction: random high-entropy data-encryption key wrapped by an Argon2id-derived key; separately protect device-bound keys. Specify recovery/loss behavior and benchmark KDF parameters.
5. Agent enrollment must use one-time enrollment, scoped device credentials, key rotation, signed task manifests, expiry, revocation and replay/idempotency protection.
6. Authorization is checked at execution time on Mother and again locally by Agent for node-specific scope. The Agent must reject expired, unsigned, out-of-scope or over-budget tasks.
7. Treat all model output, retrieved content, OSINT sources, uploaded files, plugins and task payloads as untrusted.
8. Define a secret-handling boundary; redact before logs, traces, crash reports, analytics, model context and support bundles.
9. Personal memory and WS13 customer dossiers must not be sent to WS14 workers by default. WS13, WS14, WS15 and WS16 need explicit data stores/access domains and narrowly scoped event contracts.
10. Backup must cover keys/recovery metadata, data, schemas, versions and integrity checks without exporting plaintext secrets. Test full restore to a clean device/server and verify ledger/task consistency.

## 10. WS13–WS16 isolation and product risk

- WS13 OSINT: legal source-by-source review, lawful purpose, source terms, identity-match false-positive measurement, correction/dispute and retention/deletion before public launch. Disable account-enumeration-style capabilities unless safeguards and legal authority are demonstrable.
- WS14 workforce: explicit opt-in, pause/revoke, resource quotas, signed declarative manifests, task verification, appeals and no hidden always-on compute. Personal devices must not become default workers for sensitive person-search tasks.
- WS15 ledger: immutable balanced postings, idempotent service events, holds, settlement, refunds and linked reversals. No other component mutates balances. Legal classification and payment rails remain owner/legal decisions.
- WS16 B2B: tenant isolation, business verification, scoped keys, quotes/reservations through WS15, WS14 execution, signed webhooks, SSRF/egress defense and calibrated quality claims. No direct device scheduling or ledger mutation.

These tracks should not block the initial personal-assistant vertical slice. They should be delivered only after their independent legal, security and economic gates are met.

## 11. Findings register

| ID | Severity | Finding | Required remediation |
|---|---|---|---|
| AUD-001 | Critical | No executable application/server/Agent source or build manifests exist in audited main | Treat current status as architecture-only; define and build the first vertical slice before claiming product readiness |
| AUD-002 | High | Five-product topology is inconsistent; Agent omitted from hybrid product-family section; Mother Console missing from proposed repository app layout | Establish canonical five-product model and update all master docs/WBS/layout |
| AUD-003 | High | WS09 calls Windows Agent a client subproject but does not define installable server/Linux Agent product boundary | Define Agent runtime, supported OS matrix, package/installer, identity and task protocol |
| AUD-004 | High | No cross-product contract registry or generated schema/client strategy | Freeze versioned identity/device/task/permission/event/model/backup contracts before parallel implementation |
| AUD-005 | High | No measured performance, memory, startup, battery or server cost evidence | Add benchmark harness and minimum device/host matrix; set SLOs after measurement |
| AUD-006 | High | No end-to-end security implementation or threat model evidence | Threat model all five products; test enrollment, revocation, admin separation, Agent sandbox and prompt-injection boundaries |
| AUD-007 | High | No executable backup/restore or recovery drill | Implement encrypted export/backup and clean restore tests before relying on memory/task persistence |
| AUD-008 | Medium–High | WS01 planning, WS04 workflow and WS14 scheduler can overlap task ownership | Define planner proposal vs durable workflow state vs worker assignment boundaries |
| AUD-009 | Medium–High | WS03 memory and WS07 synchronization include overlapping synchronization language | WS03 owns memory semantics; WS07 owns transport/conflict delivery; WS08 owns backup/recovery |
| AUD-010 | Medium | WS05 plugin/MCP and WS06 authorization boundaries are vulnerable to conceptual coupling | Keep integration protocol separate from policy, sandbox and execution authorization |
| AUD-011 | Medium | Candidate catalogue is broad and may encourage premature multi-framework adoption | Reduce to two candidates plus defer/build-nothing per actual MVP requirement |
| AUD-012 | Medium | Current CI validates documentation structures, not application behavior or complete transitive SBOMs | Add platform build, test, SBOM, signing and artifact verification workflows when manifests exist |
| AUD-013 | Medium | Research document carries a date later than audited baseline | Confirm/correct date and ensure audit provenance is chronologically clear |
| AUD-014 | Medium | Mother Console privileged lifecycle is under-specified | Separate admin API, identity, installer, secrets, elevation and audit trail from Desktop |
| AUD-015 | Medium | Agent's offline/revocation/expiry semantics are not specified end-to-end | Define lease expiry, cancellation checkpoints, offline restrictions and reconciliation behavior |

## 12. Dependency-aware implementation roadmap

### Phase 0 — Freeze scope and contracts

1. Approve five-product topology and platform support matrix.
2. Identify one accountable owner per WS and leaf package.
3. Define trust zones and threat model.
4. Define canonical IDs, versioned task envelope, task states, errors, permissions, device identity and event schema.
5. Define data classification, remote escalation policy, retention and backup ownership.
6. Record owner decisions in ADRs; keep unapproved candidates Proposed.

**Exit:** no contradictory product definitions; contracts and owners are reviewable; no implementation depends on unresolved security semantics.

### Phase 1 — Core local-first Mobile vertical slice

1. Android app shell and navigation without model dependency.
2. Local persistence and migrations; encrypted sensitive storage boundary.
3. Deterministic command/intent router and local task lifecycle.
4. One provider-neutral model interface with a fake/test adapter.
5. Local model proof of concept only after device benchmark.
6. Basic memory, task status, offline behavior and explicit confirmation UI.
7. Unit and instrumentation tests on minimum supported device.

**Exit:** core interaction works offline; app starts without model load; no side effect is executed from untrusted model text.

### Phase 2 — Shared client contracts and Windows Desktop

1. Generate or share typed contracts from the canonical schema.
2. Build Desktop as a user-facing Windows client with its own identity and installer.
3. Add local file access and user-approved integrations through scoped adapters.
4. Validate accessibility, keyboard navigation, packaging, startup and memory.
5. Pair Mobile and Desktop on LAN through WS07.

**Exit:** two user clients pair, exchange permitted state and continue local operation during disconnect.

### Phase 3 — Mother server foundation

1. Deploy one Mother modular-monolith process on an owner-controlled host.
2. Implement device registry, authentication, task API, durable task state and audit.
3. Add server model gateway and one optional complex-reasoning task.
4. Implement quotas, admission control, health, graceful shutdown and restart reconciliation.
5. Add encrypted backup and restore for Mother-owned state.

**Exit:** a paired client submits one server task; Mother returns durable status/result; offline and timeout outcomes are not misreported.

### Phase 4 — GLAFIRA Agent

1. Define cross-platform Agent contract and supported OS targets.
2. Implement enrollment, scoped credentials, rotation, revocation and signed manifests.
3. Implement one harmless bounded task (for example, capability report or isolated file hashing) with resource caps.
4. Add sandbox/process isolation, consent, pause/cancel, expiry and audit.
5. Build signed installers/packages and safe update/rollback.
6. Add Mother–Agent integration and clean-node reinstall/recovery tests.

**Exit:** revoked/expired Agent cannot start new work; a task cannot exceed declared scope or resource budget; result is traceable to signed assignment.

### Phase 5 — Mother Console

1. Define separate privileged admin API and role model.
2. Implement separate Windows app identity, secure pairing and operator MFA/step-up authentication where required.
3. Add Mother health/configuration, backup/restore, deployment/update and Agent inventory operations.
4. Ensure private user content is hidden by default and privileged actions are audited.
5. Add recovery access and admin-session revocation tests.

**Exit:** Mother can be operated without using GLAFIRA Desktop; ordinary user identity cannot perform admin actions.

### Phase 6 — iOS client and cross-platform parity

1. Compare Compose Multiplatform with native SwiftUI using the same representative screens.
2. Validate VoiceOver, Dynamic Type, focus, navigation, background constraints, startup and memory.
3. Implement iOS client and secure storage/backup integration.
4. Test Android/iOS/Desktop state contracts and offline reconciliation.

**Exit:** approved accessibility and platform capability gates pass; no promise of continuous iOS background sync where OS constraints prevent it.

### Phase 7 — Voice and richer memory

1. Add push-to-talk capture and permission UX.
2. Compare offline STT engines and Russian accuracy on a representative corpus.
3. Add TTS separately with independent voice/model license review.
4. Add retrieval only where FTS5/search benchmarks show a measurable gap.
5. Add optional vector retrieval behind an adapter only after quality and memory benchmarks.

**Exit:** voice can be disabled without affecting core; model assets are versioned, verified and separately licensed.

### Phase 8 — WS13, WS14, WS15 and WS16 gated products

1. WS13 source/legal matrix, purpose gate, evidence provenance, false-match testing and correction flow.
2. WS14 opt-in node registry, task catalogue, resource scheduling, verification, anti-fraud and appeals.
3. WS15 ledger invariants, idempotency, concurrency, reconciliation, refunds and legal/accounting review.
4. WS16 tenant onboarding, quote/hold integration, campaign API, webhook security and cost-per-verified-result.
5. Keep each service's data and access domain separate; integrate only via versioned authenticated events.

**Exit:** each track passes independent legal/security/quality/economic acceptance; no broad release based solely on architecture documents.

### Phase 9 — Production hardening

1. SBOM and dependency/license checks for every distributable.
2. Signed reproducible builds, staged rollout and rollback.
3. Load, soak, failure-injection and disaster-recovery exercises.
4. Security review and vulnerability response process.
5. Cost and operational burden review; publish only evidence-backed SLOs.

## 13. Critical dependency graph

- Product topology → threat model → identity/device/task contracts → Mobile local slice.
- Task contract + identity/policy + storage/recovery → Mother server.
- Mother API + Agent identity + signed manifest + sandbox + lifecycle → Agent.
- Mother admin API + privileged roles + audit → Mother Console.
- Shared contract + platform security + UI evaluation → Desktop and iOS.
- Model abstraction + privacy policy + benchmark corpus → local/server model selection.
- Data ownership + schema migrations + encryption + restore test → production memory and ledger.
- WS14 task verification + WS15 ledger contract → rewards/settlement.
- WS13 lawful-source gates + evidence provenance → OSINT release.
- WS14 + WS15 + tenant isolation + webhook controls → WS16 campaign platform.

## 14. Acceptance and audit exit criteria

The audit can be considered implementation-ready only when:
- Every product has a boundary, owner, target OS, installer/update lifecycle, trust level and acceptance tests.
- Every WS00–WS16 has one accountable owner, explicit inputs/outputs, dependencies and no duplicate source of truth.
- Core local workflow works offline and does not require a model.
- Mobile/Desktop/Mother/Agent pairing, revocation, task expiry, cancellation and reconnect are tested.
- Mother Console is demonstrably separate from Desktop and least-privileged.
- Backup restore is proven on a clean environment.
- Performance reports include reproducible startup, RAM, CPU/GPU, battery, storage, network and server cost results.
- All selected components have exact version/license/platform/security evidence and owner-approved ADRs.
- Critical and High findings are closed or explicitly accepted by the owner; legal/license uncertainty blocks distribution decisions.

## 15. Owner decisions still required

The repository's owner decision queue remains open. The following decisions are gating, not silently inferred:
1. Minimum supported Android/iOS and Windows hardware/OS profiles.
2. Mother deployment OS and self-hosted-only vs optional hosted policy.
3. Whether Desktop and Mother Console should use native WinUI/.NET, Tauri or another framework after benchmark.
4. Supported Agent OS targets for first release (Windows only vs Windows + Linux).
5. iOS accessibility parity as a hard gate and CMP vs SwiftUI choice.
6. Which data may leave Mobile/Desktop, and which categories must remain local.
7. Recovery model when passphrase and all trusted devices are lost.
8. Local model minimum capability vs deterministic-only first release.
9. WS13 lawful-use and jurisdiction scope.
10. WS14 worker task categories and explicit participation/resource policies.
11. WS15 credit/token legal classification, transferability and issuance.
12. WS16 B2B customer verification, pricing, custody/payment and service-level claims.
13. Project license and distribution policy.

## 16. Final recommendation

Proceed in this order: **canonical five-product architecture → contracts/security model → Android local-first vertical slice → Windows Desktop → Mother server → GLAFIRA Agent → Mother Console → iOS parity → voice/advanced memory → gated WS13–WS16 → production hardening**.

This sequence minimizes early infrastructure and paid-service cost, avoids duplicate frameworks and services, proves the core interaction before expanding, and gives Agent a first-class role without confusing it with Mother or either Windows client.

No runtime technology, model provider, database, project license, token classification, payment rail, legal basis or performance target is approved by this audit. Those remain explicit owner decisions backed by ADRs and measurements.


## 17. Remediation work added to PR #19

The following architecture corrections are now included in this PR branch (they are proposed contracts and plans, not runtime implementations):

- `docs/architecture/PRODUCT_TOPOLOGY.md`: canonical five-product boundary and product-to-WS responsibility map.
- `docs/architecture/CROSS_PRODUCT_CONTRACTS.md`: versioning, idempotency, task envelope/lifecycle, producer/consumer ownership and explicit WS01/WS04/WS14 plus WS03/WS07/WS08 boundaries.
- `docs/architecture/AGENT_SECURITY_LIFECYCLE.md`: enrollment, node credentials, signed manifests, sandboxing, resource limits, revocation, offline rules, updates and acceptance tests.
- `docs/architecture/BACKUP_RESTORE_VERIFICATION.md`: backup manifest, isolated restore protocol, integrity checks, recovery evidence and clean-environment test scenarios.
- `docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md`: device/host matrix, startup, memory, CPU/GPU, battery, latency, throughput and reproducibility method.
- Master architecture, hybrid architecture, repository layout, roadmap, WBS and WS03/04/07/08/09 READMEs now link to or state the canonical boundaries.
- `scripts/validate_architecture_contracts.py` and `.github/workflows/architecture-contract-check.yml` add a PR check that runs specifically when architecture documents and ownership definitions change.

### Remediation status

| Finding | Action in this PR | Status |
|---|---|---|
| Product family inconsistency | Canonical topology plus master/hybrid/layout/roadmap/WBS references | Addressed in documentation |
| Missing cross-product contracts | Contract families, task lifecycle and ownership rules | Addressed as proposed v1 contract |
| WS01/WS04/WS14 overlap | Planner vs durable workflow vs worker assignment boundary | Addressed in documentation |
| WS03/WS07/WS08 overlap | Memory semantics vs synchronization transport vs backup/restore | Addressed in documentation |
| Agent security lifecycle | Enrollment, signed scope, sandbox, limits, revocation and rollback tests | Design gate documented; implementation remains future work |
| Backup/restore evidence | Clean restore scenarios and verification requirements | Test plan documented; executable restore remains future work |
| Performance evidence | Reproducible benchmark matrix and measurements | Test plan documented; measurements remain future work |
| CI did not run on audit docs | New path-filtered Architecture Contract Checks workflow | Workflow added; PR run result must be verified |

No Agent runtime, backup engine, model, database, framework, OS support matrix, numerical SLO or legal/economic decision is approved by these documentation changes.
