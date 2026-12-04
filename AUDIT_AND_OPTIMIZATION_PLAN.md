# Independent Architecture Audit and Optimization Plan

**Audit date:** 2026-12-03  
**Scope:** repository architecture, workstream decomposition, technology alternatives, resource/cost profile, security boundaries, design system, delivery sequence and existing automation.  
**Status:** independent recommendations for owner review. This report does not approve a project license, dependency, token model, legal basis, production SLA or platform commitment.

## 1. Executive assessment

The repository is an architecture and governance proposal, not an executable product yet. The current main branch contains workstream descriptions and research documents; the open architecture PR adds governance, dependency/token validation and WS13–WS16 proposals, but no application runtime or end-to-end product slice. This is an appropriate research stage, but the current architecture risks becoming too broad before a minimal product has been proven.

**Primary recommendation:** use a local-first modular monolith as the first deployable topology, with strict internal contracts and replaceable adapters. Do not begin with microservices, a distributed event platform, multiple databases, a separate server control plane, or independent deployments for every workstream. Preserve the option to split a module only when measured scale, security isolation, independent release cadence or operational ownership justifies it.

The highest-value optimization is scope and topology reduction, not adding more frameworks.

## 2. Recommended target architecture

### 2.1 First deployment: modular local core

One user-owned Core process/application boundary should initially host:
- task and workflow state;
- model/provider routing;
- tool registry and deterministic authorization;
- user-approved execution;
- local memory and search;
- audit/event records;
- backup/restore coordination;
- platform capability adapters.

Use explicit module interfaces and dependency direction. Keep UI, model runtimes, provider APIs, storage engines and transport protocols behind adapters. A single process does not mean one giant module or shared mutable global state.

### 2.2 Optional second tier: self-hosted bridge

Add a separate bridge only when multi-device remote access or network-worker coordination needs it. The bridge should be stateless where possible; durable state remains in the authoritative Core/data layer. It must not become a second source of truth for identity, permissions, balances or task completion.

### 2.3 Distributed services: evidence-gated

Separate a module into a service only when at least one measurable trigger is met:
- independent scaling or availability requirement;
- privileged execution must be isolated at OS/process/network level;
- a separate trust/legal boundary exists;
- independent release/ownership is necessary;
- a measured resource bottleneck cannot be solved inside the current process.

Every split adds deployment, authentication, observability, retries, schema evolution, backup and incident-response costs. Document those costs in the ADR.

## 3. Block-by-block alternatives

| Block | Recommended first choice | Alternatives to retain | Avoid initially |
|---|---|---|---|
| 01 AI Core | Small typed task state machine / DAG executor inside Core | Koog or another library after a focused spike; LangGraph for a server/Python tier | Building a generic multi-agent framework before one reliable workflow exists |
| 02 AI Engines | Provider-neutral interface; local llama.cpp adapter where supported; direct cloud adapters as opt-in | Ollama for desktop/server-managed local inference; LiteLLM for optional server proxy; vLLM for capable GPU server | Running Python proxy/server infrastructure on mobile; routing by model popularity instead of measured task/device fit |
| 03 Memory | SQLite + FTS5 and explicit metadata/provenance as baseline | sqlite-vec when semantic retrieval proves useful; LanceDB for desktop/server workloads | Requiring a vector database, graph database and separate knowledge server for v1 |
| 04 Workflow | Persisted task state machine, idempotent commands and bounded retries in Core | Temporal for durable long-running distributed workflows; n8n/Node-RED for user-facing automation | Deploying Temporal, broker and automation engine together before requirements justify them |
| 05 Integration | Narrow typed internal tool contract and adapter registry | MCP adapter for interoperability; direct REST/WebSocket connectors | Treating MCP as authorization, sandbox or trust boundary |
| 06 Identity/Security | Device-bound keys, least privilege, policy checks at execution, exact-action approval | libsodium/OS key stores; OPA/Casbin only if policy complexity warrants them | Self-hosting Keycloak/OpenBao on a single-user phone; passphrase as the raw master encryption key |
| 07 Bridge/Network | LAN pairing with authenticated encrypted channel; explicit remote-access opt-in | WebRTC/libp2p for demonstrated NAT/P2P requirements; Headscale for owner-managed remote network | Always-on public relay/control plane and mandatory third-party VPN |
| 08 Data/Backup | SQLite/local files + portable encrypted backup format and restore verification | Restic/Kopia desktop adapter; native cloud storage adapters as optional targets | Treating sync as backup; assuming Restic or Syncthing is a universal mobile library |
| 09 Clients/UI | Android-first vertical slice; KMP domain contracts; compare CMP with native SwiftUI | Flutter for a unified UI alternative; Tauri only for a justified web/desktop admin surface | Maintaining CMP + Flutter + Tauri as simultaneous production stacks |
| 10 Voice/Multimodal | Separate optional STT/TTS adapters; push-to-talk first | whisper.cpp, sherpa-onnx, Vosk; platform-native speech services as opt-in | Always-on listening or bundling large models/voices into the base APK |
| 11 Observability | Structured local logs, bounded event history, privacy allowlist, performance counters | OpenTelemetry export adapter; Prometheus/Grafana for self-hosted operations | Cloud telemetry by default; logging prompts, memory, tool payloads or secrets |
| 12 Lifecycle | Reproducible platform-native builds, signed updates, rollback and migration checks | Cosign/Sigstore for suitable artifact signing flows; Renovate for dependency updates | Containerizing every client component; auto-updates without signature and rollback |
| 13 External Kadrovik | Separate product boundary and lawful-source connector interface | Manual research workflows and approved source adapters | General-purpose people dossiers, account enumeration or unrestricted scraping |
| 14 Network Workforce | Optional opt-in worker plane with declarative signed tasks and strict quotas | Central-only execution for sensitive or low-volume tasks | Treating personal devices as a free always-on compute pool |
| 15 Token Economy | Start with a non-transferable internal accounting ledger only if product need is proven | External payment provider / regulated custody after legal review | Public token, fiat peg, transfer, sale or yield claims before legal and economic validation |
| 16 B2B Campaigns | Thin tenant/campaign intake and reporting layer over WS14/WS15 contracts | CSV/API batch intake; webhook delivery | Duplicating task execution, balances or verification inside the B2B layer |

These are architecture recommendations, not verified vendor endorsements. Exact versions, licenses, platform support, maintenance and security advisories must be checked at selection time.

## 4. Cross-cutting corrections and simplifications

1. **One authoritative owner per data domain.** Core owns task lifecycle; WS06 owns identity/policy; WS08 owns durable storage/backup semantics; WS14 owns worker assignment/execution evidence; WS15 owns ledger postings; WS16 owns customer campaigns. Other blocks consume versioned contracts and cannot mutate another block's authoritative records.
2. **Avoid duplicate workflow engines.** WS01 orchestration plans AI work; WS04 persists business/workflow execution. Define their interface so the AI planner cannot become a second durable scheduler.
3. **Separate memory from knowledge ingestion.** Personal memory is small, curated and user-controlled. Knowledge base is source-linked, permission-aware and re-indexable. Do not merge both into one opaque vector store.
4. **Separate synchronization from backup.** Sync propagates changes and needs conflict semantics; backup preserves recoverable historical states and needs integrity/restore tests.
5. **Separate protocol from policy.** MCP, REST, WebSocket and plugins are transport/integration choices. Authorization, argument validation, sandboxing and approval stay in Core.
6. **Separate inference from orchestration.** Model routing selects a provider/runtime; orchestration owns task state and sequencing. A provider outage must not corrupt task state.
7. **Use events selectively.** Start with in-process domain events and a transactional outbox only at external delivery boundaries. Add NATS/RabbitMQ only when durable cross-process fan-out, replay or independent consumers are required.
8. **Do not assume all workstreams are v1.** WS13–WS16 should remain independent product tracks; they must not block a personal GLAFIRA vertical slice unless a concrete dependency is demonstrated.

## 5. Resource and cost optimization

- Make local inference optional per device profile. The base app must work with a remote provider or a small local model without downloading multi-gigabyte assets at installation.
- Use model capability metadata (context, tools, vision, audio, JSON, streaming), measured latency and estimated cost; do not rely on model names or parameter count alone.
- Add hard per-task context/token/time/memory budgets, cancellation and bounded retries.
- Use SQLite/FTS5 before vector search. Add embeddings only when a retrieval benchmark demonstrates meaningful improvement.
- Keep server-only dependencies out of Android/iOS dependency graphs.
- Treat STT/TTS/model weights as separately downloaded, checksummed, removable assets with independent licenses.
- Prefer on-device telemetry and opt-in export; enforce retention/rotation and redact before enqueueing.
- Use adaptive sync and platform-native background scheduling; do not poll frequently or promise continuous iOS background execution.
- Define three tested profiles: constrained mobile, normal desktop and optional self-hosted server. Publish measured RAM, storage, startup, battery and network budgets for each.

## 6. Security and correctness gates

Device identity for trust and workforce routing must use an opaque, revocable installation-enrollment reference bound to cryptographic keys. It must not use hardware fingerprinting and must not be represented as proof of a person's identity. The Kadrovik proposal must consume that enrollment reference plus auditable task evidence; it must not introduce a separate fingerprint identity model.

Before implementation of sensitive features, require:
- threat model and data-flow inventory;
- explicit data classification and retention/deletion rules;
- device identity bound to cryptographic keys, revocation and rotation;
- approval bound to exact action, arguments, resources and expiry;
- sandbox/resource/network limits for tools and worker tasks;
- prompt-injection defenses for retrieved content and external tool output;
- idempotency keys and replay protection for commands, payments and webhooks;
- append-only audit events for consequential operations;
- backup integrity checks and a demonstrated restore drill;
- dependency, asset, model and voice provenance with exact license evidence;
- no secrets, raw prompts, private memory or tool payloads in default telemetry.

For WS13/WS16, legal purpose, source terms, sensitive-data handling and customer verification are launch gates, not later documentation tasks. For WS14, participation must be opt-in, visible, resource-limited and revocable. For WS15, a ledger is not a regulated escrow/custody arrangement and a token is not automatically a fiat-equivalent asset.

## 7. Delivery sequence optimized for learning

### Stage A — architecture freeze for one vertical slice
Choose one mandatory first client and one deployment profile. Specify a narrow Core API, task state model, provider contract, tool contract, local data schema, audit events and restore format. Defer the rest.

### Stage B — end-to-end proof
Implement one client → one model provider → one read-only tool → deterministic permission check → explicit approval for one side effect → persisted task/audit record → export/backup → restore verification. Test offline, provider timeout, app restart, cancellation, duplicate command and permission revocation.

### Stage C — harden and measure
Benchmark on the weakest supported phone and a desktop. Measure cold start, peak RAM, storage, battery/network cost, p50/p95 latency, task success, cancellation and restore success. Use results to select runtime, UI and storage.

### Stage D — add capabilities selectively
Add memory retrieval, voice, sync, remote bridge, plugin/MCP support and worker network only when acceptance tests and product need exist. Keep each optional and removable.

### Stage E — separate services only on evidence
Use the service-splitting triggers in section 2.3. Every service split must include operational owner, SLO, deployment/rollback, schema compatibility, observability, backup and incident response.

## 8. Findings against current repository structure

- The repository currently contains architecture/research documents and validation scripts, not the application implementation. Avoid language that implies a working cross-platform product.
- The Contracts v1 compatibility directory contains a small set of positive example fixtures and one expected-denial authorization example (`agent-denied-scopes.example.json`). The denial example is illustrative data, not executable authorization coverage. Negative schema cases, replay, concurrency and backward/forward compatibility fixtures, plus an executable compatibility harness, are not complete; architecture inventories must not list them as present.
- The 00–12 workstreams are useful as a responsibility map but do not map one-to-one to deployable services or repositories.
- The catalogue is too broad to act as a shortlist. Keep no more than two serious candidates per requirement until an evaluation has evidence.
- Several workstreams overlap conceptually (01/04, 03/08, 05/06, 07/08, 11/12). The ownership rules in section 4 should be used to resolve overlap.
- WS13–WS16 expand product scope substantially. Keep them separately gated; do not make them prerequisites for the personal assistant.
- The framework matrix should evaluate one real screen and one end-to-end vertical slice, not compare frameworks only by feature lists.
- The current design token scaffold and contrast checker are useful structural controls but do not establish accessibility compliance without real semantic token pairs and native assistive-technology tests.
- License/provenance scripts provide structural checks only. They cannot establish license compatibility, asset rights, or SBOM completeness unless build pipelines actually generate and attach SBOMs.
- CI should eventually test the validators themselves, run on relevant changes and report skipped/empty evidence distinctly from a pass.

## 9. Immediate owner decisions needed (one at a time)

1. First mandatory client and minimum device profile.
2. First deployment profile: local-only or personal multi-device LAN.
3. Whether cloud inference is opt-in per action or enabled by a persistent owner policy.
4. Whether cross-device sync is required for the first usable release.
5. Whether a non-transferable internal credit ledger is needed at all in the first release.
6. Whether iOS accessibility parity is a hard release gate.

These decisions should be polled individually. Until then, implementation should target only reversible, low-risk foundations and avoid selecting frameworks or financial/legal models.

## 10. Audit conclusion

The strongest path is **less infrastructure, fewer simultaneous frameworks, explicit data ownership, one working vertical slice, measurable resource limits and evidence-gated expansion**. Keep the existing 00–16 workstream map, but treat it as a responsibility/WBS map—not as a deployment architecture.

No vendor, runtime, database, framework, project license, token classification, price, SLA or legal basis is approved by this report.

## 11. Corrections made during this audit

- Added this audit and optimization plan and linked it from the repository README.
- Corrected malformed literal newline escapes in the README document list and added the WS16 document link.
- Added the modular-monolith-first topology and explicit service-splitting gate to the master architecture.
- Refined the roadmap around one measurable end-to-end vertical slice and failure/recovery tests.
- CI review exposed a Python regular-expression defect in `scripts/verify_wcag_contrast.py`: the hex digit range `[0-9A-Fa-F]` was invalid and caused the accessibility check to crash before evaluating colors. Corrected it to `[0-9A-Fa-f]`.
- The corrected accessibility token workflow subsequently completed successfully on the new branch head. The license/provenance workflow was still running at the time of this report update; its final result must be checked separately.
- No application runtime, package dependency, framework, project license, financial rule or token parameter was selected by these edits.


## 12. Hybrid Phone + Server architecture integration

The owner supplied a two-tier operating model: the phone handles fast interaction, local intent classification, short answers, offline assistance and personal controls; the optional GLAFIRA Server handles larger-model reasoning, coding agents, Kadrovik OSINT, B2B workloads, analytics and anti-fraud. This is a logical responsibility split, not approval for rented infrastructure or a specific deployment.

The detailed proposal, contracts, failure semantics, security requirements, block alternatives and acceptance tests are maintained in [Phone + Server Hybrid Architecture](docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md).

Key recommendations:
- Phone-first and offline-capable; server is an optional escalation tier, not a mandatory dependency.
- Local intent classification produces versioned typed commands. Deterministic validation and the permission engine—not confidence scores or model text—decide whether an action may execute.
- Escalation is selective and context-minimized; never forward all messages or personal memory by default.
- Identity, permissions, durable task truth and WS15 ledger remain under single authoritative owners.
- Side effects require exact-argument approval where appropriate, idempotency and auditable execution.
- Offline queue/reconnect semantics distinguish pending, accepted, unknown outcome and completed states; financial or permission facts must never use last-write-wins.
- Start as modular components; split server-side modules only after measured scaling, isolation, legal-boundary or release-ownership evidence.

### Intent-router examples and safety contract

The following are classification examples, not executable instructions or authorization:

```json
{"intent":"buy_tokens","amount":1000,"confidence":0.92}
```

```json
{"intent":"check_balance","confidence":0.97}
```

buy_tokens is a proposed financial action: validate amount and explicit unit/currency, account, quote, limits and balance; obtain exact-action user confirmation; then delegate to the authoritative ledger/payment boundary with idempotency. No real-money integration is approved by this example.

check_balance is read-only. A cached value must carry a freshness timestamp; the authoritative ledger remains the source of truth. Confidence is neither authorization nor a correctness guarantee. Missing/ambiguous fields, invalid ranges, unknown intents or uncalibrated low confidence must lead to rejection or clarification.

### Revised block development options

- WS01: small on-device intent router + typed planner; server complex planner only when needed.
- WS02: quantized local inference behind a provider-neutral adapter; larger Qwen/DeepSeek candidates behind an optional server gateway; select only after license and hardware benchmarks.
- WS03: local encrypted SQLite/FTS5 baseline; server knowledge retrieval is scoped and never implicitly receives personal memory.
- WS04: local durable queue first; distributed workflow engine only for proven long-running jobs.
- WS05: typed capability adapters on both tiers; MCP is interoperability, not authorization.
- WS06: device keys and local permissions plus server device registry, revocation, quotas and execution-time policy.
- WS07: authenticated LAN pairing first; remote relay/P2P only when requirements justify it.
- WS08: encrypted export/restore on phone; optional remote backup; sync remains distinct from backup.
- WS09: Android-first fast UI; desktop/server console later; cross-platform UI choice gated by real accessibility and resource evidence.
- WS10: push-to-talk and local STT/TTS first; heavier server processing optional.
- WS11: privacy-safe local logs; server metrics/traces opt-in and allow-listed.
- WS12: signed mobile updates and rollback; isolated reproducible server/worker deployments where needed.
- WS13: phone as approval/client surface; OSINT source adapters isolated and legally reviewed on server.
- WS14: phone may inspect/approve; workers are opt-in, quota-bound and revocable; no always-on personal-device compute assumption.
- WS15: phone balance/confirmation UX; sole authoritative double-entry ledger on trusted backend; no model/UI/worker balance writes.
- WS16: phone is not the B2B execution tier; tenant-isolated server platform reuses WS14/WS15 contracts without duplicating execution or ledger.

### Additional acceptance gates

Test airplane-mode operation, typed-intent schema rejection, confidence/permission separation, stale balance display, duplicate financial request idempotency, selective context transmission, server timeout/restart/reconnect, device revocation, tenant isolation and backup/restore consistency. Measure phone RAM, battery, latency, storage and bandwidth alongside server cost and p50/p95 latency. No model size, provider, hosting model or performance claim is approved without evidence.

## 13. Explicit product-family clarification

The architecture scope includes distinct user clients and a server product:
- GLAFIRA Android and iOS: mobile user applications.
- GLAFIRA Desktop: Windows application for end users.
- GLAFIRA Mother: server platform.
- GLAFIRA Mother Console: separate Windows desktop application for operating and administering Mother.

GLAFIRA Desktop and Mother Console are not interchangeable. They require separate app identities, user/admin privilege boundaries, release/install/update channels and user journeys. Mother Console administers the server; it is not the primary Windows user client. GLAFIRA Mother is the server platform and is not defined as a Windows GUI.

The current audit is therefore not yet a complete product-family audit. The next audit pass must inspect the architecture of each product, map WS00–WS16 responsibilities and shared contracts, compare implementation/runtime/packaging/update alternatives, and test end-to-end flows across Android, iOS, Windows Desktop, Mother server and Mother Console. Include offline/local operation, server pairing, security, backup/restore, resource budgets and cost. This clarification is a required audit scope item, not a claim that these applications already exist as implemented deliverables.
