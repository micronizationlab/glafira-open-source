# Hybrid Phone + Mother Desktop / Future Server Architecture

**Status:** broader hybrid architecture proposal. The current two-app test profile is already decided by [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md); this document's separately deployed server tier is a possible future extension, not a required third application for current testing.

> **Current test profile:** GLAFIRA Android runs on the phone; GLAFIRA Mother Desktop runs on the Windows laptop and contains a small local Mother core. Each application has its own local core/runtime and SQLite. They communicate through Bridge using REST + WebSocket. There is no separately deployed GLAFIRA Server application in this current setup. Android remains operational when the laptop is off. Mother Desktop is authoritative only for data explicitly designated as shared/synchronized; Android-only local data remains under Android control. See ADR-0005 for the complete owner-approved sync policy.

No runtime, provider, model size, hosting model, database, financial operation or future server deployment topology is approved merely by this proposal.

## 1. Product principle

GLAFIRA is a two-tier hybrid system:

- **Phone:** autonomous, local-first personal assistant and control surface. It remains useful when the server or network is unavailable.
- **Mother Desktop (current test pair):** local Windows application with a small Mother core, paired directly with Android through Bridge.
- **GLAFIRA Server (future option only):** optional user-controlled compute and coordination tier for workloads that exceed the devices' practical resource, data-access or collaboration limits. It is not part of the current test deployment.

The server supplements the phone; it must not be a mandatory dependency for ordinary personal assistance, local tasks or safe offline workflows. “Server” is a logical role, not a commitment to rented cloud infrastructure. It may be self-hosted, privately operated or hosted only after an explicit owner decision and cost/privacy review.

## 2. Responsibility split

### Phone tier

- Fast UI and immediate interaction.
- Small, quantized on-device model where benchmarks justify it.
- Intent classification, entity/parameter extraction and confidence estimation.
- Short answers and local offline assistance.
- Local task queue, task status and user-visible confirmations.
- Local memory access subject to privacy policy.
- VPN, balance and task control through typed application APIs, never direct model-generated shell commands.
- Secure storage of device credentials and locally available data.
- Explicit indication when a request is local, queued for server, or awaiting synchronization.

### Server tier

- Larger Qwen / DeepSeek model candidates and other replaceable inference providers.
- Complex reasoning and multi-step planning.
- Coding bots and repository automation in isolated workspaces.
- Kadrovik OSINT workloads through separately approved source adapters and legal/privacy controls.
- B2B workflows with tenant isolation and customer-facing data boundaries.
- Analytics and anti-fraud signals, with human review for consequential decisions.
- Shared coordination for distributed tasks, subject to quotas, audit and revocation.

These are workload categories, not approvals to deploy named models, collect particular OSINT sources, or automate consequential decisions.

## 3. Request routing

Recommended request path:

1. Phone UI captures the user request.
2. Local intent router classifies the request and extracts a typed payload.
3. Deterministic schema validation checks required fields, types, ranges and allowed enum values.
4. A local policy/routing layer decides whether the request can be handled locally, needs clarification, or may be escalated to the server.
5. Before escalation, the client minimizes context and checks the task's data-sharing policy.
6. Server authenticates the paired device, applies server-side authorization and quotas, and routes to an approved model/agent adapter.
7. Tool execution is isolated and separately policy-checked; model output alone never authorizes a side effect.
8. Results return with task ID, status, provenance and any required confirmation.
9. Phone persists the user-visible result and reconciles queued state idempotently.

Do not forward every chat message or the entire personal memory to the server. Escalation is selective and task-scoped. The user must be able to see when data leaves the device and disable remote processing.

## 4. Typed intent contract

Illustrative payloads:

```json
{
  "intent": "buy_tokens",
  "amount": 1000,
  "confidence": 0.92
}
```

```json
{
  "intent": "check_balance",
  "confidence": 0.97
}
```

Recommended conceptual envelope (the exact wire format remains an ADR):

```json
{
  "schema_version": 1,
  "request_id": "opaque-id",
  "intent": "check_balance",
  "parameters": {},
  "confidence": 0.97,
  "origin": "on_device",
  "requires_confirmation": false
}
```

Contract rules:

- `intent` is a stable allow-listed identifier, never free-form executable text.
- `parameters` are validated against a versioned schema for that intent.
- `amount` is an integer or decimal representation with explicit unit/currency and range; never infer units silently.
- `confidence` is a model estimate, not authorization, proof of correctness or a permission grant.
- Missing or ambiguous parameters trigger clarification, not execution.
- Low confidence triggers clarification or a safe read-only fallback; thresholds must be calibrated on a representative test set, not guessed.
- Unknown intent/schema versions are rejected safely.
- Every side-effecting request carries an idempotency key and exact target/arguments.
- Logs store minimal metadata and must not leak secrets or full private prompts by default.

### Example behavior

**buy_tokens:** classification only prepares a proposed purchase request. A deterministic financial policy validates amount, unit, account, available balance, price/fees and limits. The user confirms the exact quote and action. A trusted ledger/payment component executes once using idempotency protection. Model confidence cannot authorize purchase or mutate a balance.

**check_balance:** read-only request. The phone may display a locally cached balance only with a visible freshness timestamp, or fetch the authoritative balance from the ledger service. It must not present stale cached data as current. Read access still follows account/device authorization.

## 5. Authority and data ownership

- Identity, device pairing and revocation have one authoritative owner.
- Permissions are enforced by deterministic policy at execution time, not by a model or UI label.
- Task lifecycle has one authoritative durable state owner; local offline queue entries are pending commands, not competing completed tasks.
- Token/economic balances remain exclusively owned by the WS15 double-entry ledger; no model, UI, WS14 worker or analytics job writes balances directly.
- Server model gateway routes inference but does not own user identity, permissions, balances or task truth.
- Analytics and anti-fraud produce evidence/signals, not silent irreversible decisions.
- B2B tenant data is isolated from personal user memory and from other tenants.

## 6. Offline, synchronization and failure semantics

Define explicit states such as local, queued, submitted, running, awaiting_confirmation, completed, failed, cancelled and needs_reconciliation.

- Offline-safe local actions continue locally.
- Server-only tasks are clearly queued or unavailable; never imply they ran.
- Retry is bounded and idempotent. Duplicate delivery must not duplicate purchases, postings, worker assignments or external side effects.
- Cancellation and permission revocation must be checked before execution and at appropriate long-running checkpoints.
- In the current two-app profile, reconnection reconciles by stable IDs and the Mother Desktop authority rules in ADR-0005. If a separately deployed server is approved in the future, its authority must be specified in a new ADR rather than inferred from this proposal.
- For current shared synchronized records, Mother Desktop wins conflicts regardless of timestamp; Android-only local records remain local. Do not use generic last-write-wins for financial, permission, identity or task-completion facts.
- Mother Desktop/laptop outage must not corrupt Android local data or block unrelated local features. A future server outage must have equivalent local-first failure behavior.
- Timeouts distinguish “not accepted”, “accepted but status unknown”, and “completed”; unknown outcome requires status reconciliation, not blind replay.

## 7. Security and privacy requirements

- Device pairing with mutual authentication and encrypted transport.
- Device-scoped credentials, rotation and revocation.
- Request signatures or authenticated sessions, replay protection, idempotency and bounded quotas.
- Least-privilege server agents, isolated workspaces and constrained network/file access.
- Secrets, API keys, private memory and authentication tokens are excluded from model context and ordinary logs.
- Explicit consent and data minimization for remote inference; disclose which fields/context are transmitted.
- Tenant isolation for B2B and separate trust boundaries for OSINT and code execution.
- Anti-fraud decisions require explainable evidence, appeal/human-review paths and false-positive monitoring.
- Financial and other high-impact actions require deterministic validation and exact-action user approval.
- MCP or any transport protocol is interoperability only, never an authorization boundary.

## 8. Block-by-block development options

| Block | Phone-first baseline | Server/hybrid extension | Alternatives / decision gate |
|---|---|---|---|
| WS01 AI Core | Small intent router and typed task planner | Complex planner/agent coordinator | Hand-built finite state machine first; Koog or LangGraph only after a working vertical slice and measured need |
| WS02 AI Engines | Quantized small local model; deterministic fallback | Larger Qwen/DeepSeek candidates behind provider-neutral gateway | llama.cpp / platform-native runtime on device; Ollama for managed desktop/server local inference; vLLM for capable GPU server; LiteLLM as optional gateway |
| WS03 Memory | Encrypted local store, SQLite + FTS5 baseline | Shared/server knowledge stores with explicit access scope | sqlite-vec or LanceDB only when semantic retrieval is measured to improve outcomes; personal memory is not automatically uploaded |
| WS04 Workflow | Durable local queue and state machine | Durable distributed execution and worker coordination | In-process executor first; Temporal only for proven long-running distributed workflows |
| WS05 Integration | Typed local capability adapters | Authenticated server connectors and agent tools | Direct REST/WebSocket adapters; MCP for interoperability, not security |
| WS06 Identity/Security | OS-backed device keys, local permissions, exact-action confirmation | Device registry, policy enforcement, quotas, audit and revocation | Native keystores/libsodium; OPA/Casbin only if policy complexity warrants |
| WS07 Bridge | LAN pairing and encrypted device channel | Remote access, relay and multi-device synchronization | WebRTC/libp2p/Headscale only after NAT/remote-access requirements are demonstrated |
| WS08 Backup | Local encrypted export and tested restore | Optional remote encrypted backup target | Restic/Kopia adapters for desktop/server; sync is not backup |
| WS09 UI | Fast Android-first UI and explicit connectivity/task state | Desktop operations console and B2B interfaces | Native Android + SwiftUI vs Compose Multiplatform vs Flutter; choose from vertical-slice benchmarks and accessibility evidence |
| WS10 Voice | Push-to-talk, local STT/TTS where feasible | Server transcription/synthesis for heavier workloads | whisper.cpp, sherpa-onnx, Vosk candidates; always-on voice is not a v1 assumption |
| WS11 Observability | Local privacy-safe event log and counters | Server metrics, traces and anti-fraud evidence | OpenTelemetry opt-in; no default prompt/private-memory telemetry |
| WS12 Lifecycle | Signed app updates, rollback, constrained model downloads | Reproducible server/agent deployment and isolated worker images | Native packaging; containers for server workloads only where useful |
| WS13 Kadrovik OSINT | Phone as secure client/approval surface only | Isolated OSINT service/adapters with source provenance | Manual research workflow first; source-by-source legal/privacy review before automation |
| WS14 Network Workforce | Phone can inspect/approve tasks; no always-on worker assumption | Opt-in workers with quotas, revocation, verification and consensus | Central controlled workers first; personal devices never become free always-on compute by default |
| WS15 Token Economy | Read-only balance view and exact confirmation UX | Authoritative double-entry ledger, reservations and reconciliation | Internal non-transferable accounting only if needed; no token/fiat peg, custody, issuance or pricing assumption |
| WS16 B2B Campaigns | No B2B execution burden on phone | Tenant-isolated campaign API, reporting and signed webhooks | Thin layer over WS14/WS15 contracts; no duplicate execution or ledger |

## 9. Delivery sequence

1. Freeze typed domain contracts for identity, intent, task, permissions and balance reads.
2. Build the Android local-first shell with offline status and a deterministic intent router.
3. Add the two example intents as contract tests: `buy_tokens` and `check_balance`; test invalid amount, missing unit, unknown intent, low confidence and duplicate request.
4. Implement one local model adapter and benchmark it against deterministic/rule-based classification on the minimum phone.
5. Prove one safe read-only flow end to end, including stale-balance behavior.
6. Prove one side-effecting sandbox flow with exact quote, explicit confirmation, idempotency and audit; do not connect real money until separate legal/economic approval.
7. Validate the current Android ↔ Mother Desktop Bridge pairing and synchronization behavior. Only after the current pair is stable may a separately approved future server tier be evaluated, with data-minimization and offline/reconnect tests.
8. Add coding agents, OSINT, workforce and B2B only as independently gated server modules.
9. Benchmark phone/server latency, RAM, storage, battery, bandwidth, failure rate and operating cost before selecting model sizes or splitting services.

## 10. Acceptance tests

- Phone remains usable with airplane mode enabled.
- A local intent is parsed and validated without server connectivity.
- Unknown intents, invalid types/ranges and ambiguous requests are rejected or clarified.
- Confidence never bypasses authorization or confirmation.
- A duplicate `buy_tokens` request cannot create duplicate ledger postings.
- `check_balance` clearly distinguishes current authoritative balance from stale cached data.
- Remote escalation transmits only allow-listed task context and is visible/controllable by the user.
- Server outage, timeout, restart and reconnect do not lose or duplicate tasks.
- Device revocation blocks future requests and long-running privileged execution.
- Personal memory and B2B tenant data do not cross boundaries.
- Restore from backup preserves task/ledger consistency and audit provenance.

## 11. Open owner decisions

- Is the GLAFIRA Server exclusively self-hosted/user-controlled, optionally hosted, or both?
- What is the minimum supported phone hardware and acceptable RAM/battery/latency envelope?
- Which tasks are permitted to leave the phone, and what context categories are prohibited?
- Which model/runtime is selected after device/server benchmarks and license review?
- What exact units, quote semantics, legal model and confirmation UX apply to token purchase? No financial implementation is authorized by the sample intent alone.
- What offline actions are allowed, and which require online authoritative state?
- What retention, encryption, backup and deletion rules apply to personal memory and server-side task data?

Until these decisions are recorded, the architecture remains a proposal and the first implementation should stay local-first, modular and reversible.

## 12. Product family and application topology (owner clarification)

The product family explicitly includes four distinct roles. These names are architectural product boundaries, not optional future labels:

1. **GLAFIRA Android / GLAFIRA iOS** — mobile user applications. They provide personal assistance, fast local interaction, offline capabilities and access to authorized GLAFIRA services.
2. **GLAFIRA Desktop** — the Windows desktop application for end users. It is a first-class user client, not merely a server administration tool and not a renamed Mother console. It provides the desktop user experience and connects to GLAFIRA Mother when available while retaining appropriate local capabilities.
3. **GLAFIRA Mother** — the server platform and central coordination/compute environment. It hosts server-side model routing, complex reasoning, agent execution, shared task coordination and approved server modules. It is the server product/role, not the Windows GUI.
4. **GLAFIRA Mother Console** — the Windows desktop application used to configure, operate, monitor and administer a GLAFIRA Mother server. It is an administrative client/control plane, distinct from GLAFIRA Desktop. Administrative operations require a separate privileged identity, explicit authorization, audit trail and secure pairing; an ordinary user session must not implicitly gain Mother administrator rights.

The server may run on owner-controlled hardware or another explicitly approved hosting arrangement. The Windows Mother Console connects to and manages the server; it does not mean that the server itself must be a Windows desktop application. The deployment OS/runtime remains an owner decision based on portability, security, cost and operational benchmarks.

### Product interaction model

- Mobile and GLAFIRA Desktop are peer user-facing clients with platform-appropriate local capability.
- GLAFIRA Mother is the optional server-side source of truth for shared identity/device registry, server task execution and authoritative shared services as assigned by domain contracts.
- GLAFIRA Mother Console is the privileged operator interface for Mother lifecycle, configuration, health, logs, backups, model/agent deployment and access control.
- The user-facing GLAFIRA Desktop must not be merged conceptually or in code with Mother Console. They may share UI libraries and secure transport components, but must have separate app identities, permission scopes, navigation and release/installer boundaries.
- Mobile/desktop users may work locally while Mother is unreachable; server-only work must show queued/unavailable/unknown status accurately.
- Mother Console must expose server health and operational state without leaking private user content by default.

### Revised implementation and audit scope

The next architecture audit must assess all four products independently and as one system: Android, iOS, GLAFIRA Desktop (Windows user client), GLAFIRA Mother (server), and GLAFIRA Mother Console (Windows server-management client). It must map each WS00–WS16 responsibility to one or more of these products, identify shared libraries/contracts, avoid duplicate sources of truth, and compare Windows packaging/update/security options for both desktop applications. Do not treat Desktop and Mother Console as one application.


## Canonical five-product topology (normative cross-reference)

This document's earlier phone/server split is a logical execution-tier view, not a complete product catalogue. The complete product family is five groups: **GLAFIRA Mobile (Android/iOS), GLAFIRA Desktop, GLAFIRA Mother, GLAFIRA Mother Console, and GLAFIRA Agent**. See [Product Topology](PRODUCT_TOPOLOGY.md) for canonical boundaries and interactions.

- Desktop is the Windows end-user application.
- Mother Console is a separate Windows administration application with a privileged identity, API, installer and update channel. It is not a Desktop admin mode.
- Mother is the server platform, not a Windows GUI.
- Agent is a separately installed node runtime for approved server/computer targets; it receives signed, scoped, expiring work from Mother and enforces local limits.
- Mobile and Desktop remain useful for supported local work when Mother is offline.

All product-to-product communication follows [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md). Agent enrollment, sandbox, revocation and update gates are defined in [Agent Security and Lifecycle](AGENT_SECURITY_LIFECYCLE.md). Backup/restore and performance evidence are governed by [Backup and Restore Verification](BACKUP_RESTORE_VERIFICATION.md) and [Performance Benchmark Plan](PERFORMANCE_BENCHMARK_PLAN.md).



## Owner-confirmed workload placement policy

- **Small tasks:** prefer local Android execution.
- **Medium tasks:** server quantized model.
- **Heavy tasks:** server full model or evaluated fine-tuned LoRA.
- **External Premium / special tasks:** optional external API only where allowed by data classification, consent, provider policy and cost controls.

Android model candidates are Qwen2.5-1.5B-Instruct GGUF Q4_K_M (Primary), Qwen2.5-0.5B-Instruct GGUF Q4_K_M (Low-end) and Qwen2.5-3B-Instruct GGUF Q4_K_M (High-end), using llama.cpp, 1024–2048 context and structured JSON plus short text. Server coding candidates are Qwen2.5-Coder 32B or DeepSeek-Coder-V2 33B; general analysis uses evaluated Qwen2.5/DeepSeek models; complex reasoning uses DeepSeek-R1 or another evaluated reasoning model. Exact revisions, licenses, hardware and benchmarks remain open.

A local Qwen/DeepSeek path is preferred; the specific mobile baseline is Qwen2.5 profile above. DeepSeek local deployment requires an exact model artifact and device evidence. External API is never a silent fallback. The user must be able to disable remote processing and see when task-scoped context leaves the device.

## Core agent permission examples

VPN Agent can read its own entitlement/profile status but cannot spend tokens or mutate entitlement. OSINT Bot can read public/authorized sources but cannot access private personal data. Procurement Bot can read scoped sales and inventory but cannot change prices without exact approval. Code Bot can write within its assigned sandbox but cannot execute arbitrary commands. Core checks each resource/action scope at execution time; prompt instructions are not a security boundary.


## Owner-approved deployment/model baseline — 2026-12-04

The prior proposal language saying runtime/database/model size were unapproved is superseded for v0.1. Server Core: Python/FastAPI modular monolith; PostgreSQL source of truth; Redis transient cache/coordination; Ollama serves Qwen2.5-14B-Instruct Q4_K_M. Coding profiles: Qwen2.5-Coder-14B/7B-Instruct Q4_K_M. Android: Kotlin, llama.cpp, Qwen2.5-1.5B-Instruct GGUF Q4_K_M, initial 1,024-token context. Qwen2.5-32B is a later server upgrade after measured gates. No mandatory cloud provider, vector DB, broker, workflow engine or paid hosting in v0.1. See ADR-0001.
