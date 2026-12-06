# Master Architecture Proposal

**Status: owner-approved target baseline for GLAFIRA / РРС as of 2026-12-04.** Product boundaries and the Python Core / Mother / Node / Android platform split are established. Individual dependency versions, licenses, hosting, production economics and legal decisions remain subject to ADR and evidence gates.

## Logical layers
1. **Clients:** Android, Windows Desktop Hub, Windows Agent and iOS.
2. **Access and integration:** authenticated APIs, event transport, MCP/tool adapters and external connectors.
3. **Application services:** tasks/workflows, memory/knowledge, identity/permissions, backup and observability.
4. **AI coordination:** orchestration, agent lifecycle, context handling, decision verification and model routing.
5. **Execution providers:** local runtimes, remote model APIs, tools and isolated workers.
6. **Persistence and operations:** databases, file storage, backups, logs, metrics, packaging and updates.

This is a logical separation, not a prescribed deployment topology. Small installations may combine services; larger installations may separate them.

## Boundary rules
- Define contracts before coupling implementations.
- Keep provider-specific behavior inside adapters.
- Separate authorization policy from model-generated suggestions.
- Check permissions at the point of tool execution.
- Treat external inputs, retrieved documents and model output as untrusted.
- Audit security-sensitive actions.
- Make export, backup and restore independent of one vendor.
- Version APIs and data formats; document migrations.
- Treat protocol adoption (including MCP) as independent from authorization and sandboxing.
- Keep secrets and encryption keys out of model context, logs and data-store payloads.
- Keep speech recognition separate from speech synthesis behind independent contracts.
- Keep synchronization semantics separate from backup/restore semantics; do not couple domain contracts to a particular sync or backup tool.
- Keep shared domain/client logic independent of UI framework and OS-specific capabilities.
- Build tooling and cross-platform test evidence are first-class repository concerns.

## High-level request flow
Client → identity/authorization → task service → orchestration/context → policy-checked model/tool routing → execution → validation → persistence/audit → response.

A model cannot grant itself permissions. Sensitive actions require deterministic policy checks and, where configured, explicit user approval. Approval must bind to the exact action, arguments and target resources.

## Deployment profiles to investigate
Single-device/local-only; personal multi-device LAN; self-hosted remote access; hybrid local/cloud providers. Cloud inference, telemetry and remote integrations remain opt-in and require explicit data-handling rules.

## Platform and resource gates
- Benchmark model/runtime choices on the weakest supported device, including RAM, context/KV cache, thermals, battery and OOM behavior.
- Validate iOS accessibility requirements (VoiceOver, Dynamic Type and semantic navigation) before selecting a shared UI framework.
- Define a platform-neutral backup/sync contract before selecting platform-specific implementations; do not assume continuous iOS background sync.
- Evaluate mobile storage encryption at the application/OS layer; databases must not receive encryption keys.
- Treat Windows Agent OS capabilities as a separate privileged boundary with least privilege, explicit consent, and audit evidence.
- Evaluate packaging and process/CLI integration costs for native engines and backup tools on every target platform.

## Repository organization proposal

The proposed monorepo separates:
- `docs/`: design specifications, architecture, ADRs, audits and provenance;
- `packages/`: reusable domain/client contracts and replaceable adapters;
- `apps/`: platform-specific deliverables;
- `build-logic/`: shared build conventions and reproducible toolchains;
- `tests/`: integration, system, compatibility and accessibility evidence;
- `scripts/`: reproducible token generation and dependency/asset license checks.

The detailed proposed tree and package boundaries are maintained in [docs/architecture/REPOSITORY_LAYOUT.md](docs/architecture/REPOSITORY_LAYOUT.md). The tree is a proposal, not a mandate to create empty package shells.

### Package boundary principles
- `core-shared` contains platform-neutral domain models/use cases and typed contracts, not authoritative authorization policy or secrets.
- `ui-compose` is conditional on the UI framework decision and iOS accessibility evidence; native SwiftUI remains a fallback candidate.
- Voice recognition and synthesis are separate replaceable packages with separately reviewed model/voice assets.
- Sync and backup use separate contracts and adapters. Syncthing and Restic are candidates only; Restic integration must not be assumed to be an embeddable API.
- MCP client adapters implement protocol interoperability only. Core enforces permissions, exact-argument approval, and execution isolation.
- `desktop-tauri` is optional and only exists if selected after comparison.
- Create a package only after its owner, boundary, contract, dependency direction, acceptance criteria and tests are defined.

### Design and asset sources
`docs/design/tokens.json` is the owner-approved source for the current semantic light-theme starter values, and `docs/design/tokens.schema.json` defines the enforced supported schema subset. CI validates required nested tokens, the exact eleven palette-bound contrast fixtures, including 4.5:1 text/status and 3:1 focus-indicator thresholds and calculated contrast thresholds. This does not approve a generator: Style Dictionary remains a candidate, no generated platform outputs are selected, and dark-theme/component mappings remain follow-up work.

`docs/design/asset-ledger.csv` records provenance and license evidence for fonts, icons, illustrations, marks, native binaries, and model/voice assets. A license-check script is an aid, not a substitute for human review of exact versions, transitive dependencies, bundled assets and model terms.

## Architecture decisions
Record alternatives, evidence, constraints, consequences, migration path, exact versions/licenses and review date for every material choice. Use ADR statuses (proposed, accepted, rejected, superseded) and record the decision owner. A candidate in a catalogue, dependency declaration, package directory or merged proposal is not accepted by implication. Owner decisions are explicit and separate by block. ADR guidance and template are in [docs/architecture/adr/](docs/architecture/adr/).

## Separation from GLAFIRA AI HUB
No existing code, dependencies or design decisions are inherited automatically. Reuse requires independent provenance, license, security, fitness and maintenance review.

## Design foundation (WS09.05)

The design system is a platform-independent contract and must be defined before final UI-framework selection. It covers brand identity, principles, semantic tokens, reusable component contracts, platform adaptations, accessibility and QA. Brand colors must not encode operational success; every state needs icon + text + semantic token. Owner-controlled approval/revoke/pause/restore actions and local/cloud/offline/quota/recovery states must remain explicit. Mobile layouts target approximately 360dp width and scale to multi-pane desktop.

Accessibility is a framework-selection gate: validate VoiceOver, Dynamic Type and semantic navigation on iOS. A shared Compose Multiplatform UI is conditional on passing this spike; otherwise evaluate native SwiftUI with shared KMP domain logic. Keep Flutter and Tauri as alternatives subject to platform-specific evidence. Maintain asset provenance for icons, fonts, illustrations and identity marks. The GLAFIRA flower identity and light-theme starter tokens are separately owner-approved; no UI framework is selected by that visual approval.

## Design system and shared client logic — detailed constraints (WS09.05/09.06)

The owner-approved GLAFIRA visual direction is recorded in `docs/design/DESIGN_SYSTEM_PROPOSAL.md`: light-gray canvas, white surfaces, ICQ 2003-inspired character, restrained Apple/macOS gloss and the original green five-petal flower. Separate identity colors from semantic status colors. State must be communicated by icon + text + semantic token. Local/cloud/offline/syncing, quota and persistent recovery states must remain explicit. The approved starter tokens do not select a UI framework or claim completed screen implementation.

UI diagnostics redact PII and secrets by default. Debug unlock may expose additional authorized diagnostics but must never disable secret redaction. Sensitive approvals bind to the exact action, arguments and resources. Hold-to-confirm is not the only permitted confirmation mechanism; accessible alternatives are required. Recovery-required state remains visible until resolution is verified.

WS09.06 shared client logic may own platform-neutral domain models, use cases, typed network contracts, state/events, locality metadata, approval presentation models, platform capability interfaces and generated design-token bindings. It does not own authoritative authorization policy, secrets, or platform-specific accessibility behavior. Presentation state is never a security boundary.

KMP + CMP remains a conditional candidate. Validate iOS VoiceOver, Dynamic Type, semantics, focus, nested scrolling, modal behavior, contrast, reduced motion, performance and package size. If CMP fails agreed criteria, evaluate native SwiftUI for iOS with KMP shared logic. WCAG 2.2 AA is a target complemented by native platform tests; one spike cannot establish full application compliance.


## Kadrovik products and token economy (WS13–WS15)

The project has three newly separated workstreams:

- **WS13 External Kadrovik:** customer-facing B2B/B2C OSINT research and evidence-reporting service. It requires lawful-purpose and source-access gates, source provenance, identity-match confidence, data minimization, anti-doxxing/anti-stalking controls, correction/dispute paths, retention limits and jurisdiction-specific legal review. Maigret, Holehe, FSSP, Fedresurs and GAS "Pravosudie" are research candidates only; no connector or scraping method is approved by their mention.
- **WS14 Internal Kadrovik:** control-plane service for opted-in network nodes. It handles enrollment, capability/resource profiles, task routing, bounded worker execution, result verification, anti-fraud, explainable reputation, appeals and task lifecycle. Device participation is explicit and revocable; worker tasks are signed, scoped, sandboxed and resource-limited.
- **WS15 Token Economy:** authoritative ledger and settlement service. It records authorized issuance, verified rewards, holds, service charges, refunds, reversals and audit history. WS13 and WS14 publish authenticated idempotent events; neither may directly edit balances or mint credits.

### Hard separation rules

- External OSINT workloads are not generic distributed-worker tasks. No personal device is used for person-search, account enumeration, credential discovery or sensitive personal-data processing by default. Any exception requires a separate explicit legal, privacy, consent and security decision.
- WS14 does not receive OSINT report content or customer dossiers by default. WS13 does not access node telemetry, worker identities or internal reputation records except for narrowly scoped, authorized service-to-ledger settlement metadata.
- Trust Score is explainable, versioned and appealable; no single opaque heuristic may impose irreversible sanctions. Device self-reported capabilities are not treated as attestation.
- Reward events are emitted only after verifiable task completion. Settlement is idempotent; disputes and reversals append linked transactions rather than rewriting history.
- Token consumption alone does not prove deflation or economic sustainability. Issuance, reserves, liabilities, burn, treasury transfers, service provider settlement, velocity, demand and unit economics must be modeled separately.
- The token's legal classification, sale, redemption, transferability, fiat conversion and any AML/KYC/tax obligations require jurisdiction-specific legal and accounting review. No token type, price or purchase mechanism is approved.

See [WS13 External Kadrovik](docs/products/KADROVIK_EXTERNAL_OSINT.md), [WS14 Internal Kadrovik](docs/architecture/NETWORK_WORKFORCE_ORCHESTRATOR.md), and [WS15 Token Economy](docs/economy/TOKEN_ECONOMY.md).


### WS14 operating model detail

The internal workforce proposal now defines a provisional dynamic Trust Score (0–100; proposed enrollment baseline 50), access bands (0–39 restricted verification, 40–69 standard, 70–89 trusted, 90–100 elite), typed capability-based routing, control-task sampling experiments, anti-fraud evidence handling, XP/career progression and an enrollment-scoped heartbeat/task lifecycle. These values are calibration candidates only and require owner approval, threat-model review and false-positive/false-negative evaluation.

Trust Score and XP are separate. Network type is a routing attribute, not a trust bonus; IP/location changes and root/emulator signals are not automatic fraud findings. No single control-task failure or behavioral anomaly automatically zeros a score or freezes an account. Quarantine is proportionate, reviewable and appealable.

FastAPI and PostgreSQL are selected Stage 1 technologies. Heartbeat cadence remains an implementation parameter to be measured; Android WorkManager does not guarantee immediate background execution. Agents do not submit authoritative Trust Scores. Task execution uses signed, bounded declarative manifests and local consent/resource enforcement. Verified rewards are emitted as idempotent WS15 events; worker services never write token balances directly.

### WS14–WS15 data model

The proposed user/device/task/assignment/verification schema and WS15 double-entry ledger contract remain a separate domain proposal. PostgreSQL is the selected Stage 1 authoritative store; individual workforce and ledger migrations remain gated by their own scope/ADR decisions. User balances are derived from immutable postings, and WS14 may only publish verified idempotent reward events to WS15.


### WS14 cross-validation and consensus contract

WS14 may resolve task outputs through policy-versioned majority, calibrated weighted, expert or human review, with explicit ambiguous outcomes. Each round and individual vote is auditable; disagreement does not automatically imply fraud. Trust Score is not a sole correctness weight, LLM analysis is assistive unless separately validated, and all rewards/holds/bonuses are WS15-authorized idempotent ledger events. See [consensus data model](docs/architecture/WORKFORCE_DATABASE_SCHEMA.md) and [WS14 consensus policy](docs/architecture/NETWORK_WORKFORCE_ORCHESTRATOR.md).


### WS16 — B2B Campaign Platform

WS16 provides tenant onboarding, campaign intake/import, quotes and budget reservations, campaign monitoring, result export, quality reporting and signed webhook delivery for approved distributed-workforce workloads. It orchestrates WS14 and settles only through WS15; it does not directly schedule devices or mutate balances. Sensitive-data eligibility, tenant isolation, webhook SSRF protection and evidence-based quality claims are mandatory gates. The B2B campaign proposal is documented in [WS16 Kadrovik B2B Campaign Platform](docs/products/KADROVIK_B2B_CAMPAIGNS.md).

## Optimization baseline — modular monolith first

The Stage 1 deployment topology is a **server-hosted modular monolith with local-first clients**, not a microservice fleet. The workstreams in this repository define responsibility and review ownership; they do not imply one independently deployed service per workstream.

The initial Core process may host task lifecycle, orchestration, provider routing, policy checks, tool invocation, local memory, audit records and backup coordination behind explicit module contracts. Keep platform UI, model runtimes, provider APIs, storage, transports and external integrations replaceable through adapters.

The Bridge is a required logical transport/synchronization and trust boundary in Stage 1, implemented within the FastAPI modular monolith; it is not a separate microservice by default. Additional deployable services require an ADR with a measurable trigger: independent scaling/availability, privileged execution isolation, legal/trust separation, independent release cadence, or a demonstrated resource bottleneck. The ADR must account for deployment, authentication, retries, schema evolution, observability, backup and incident-response overhead.

For Stage 1, PostgreSQL is the authoritative server database; SQLite is limited to client-local cache, drafts, settings and durable outbox. Add vector retrieval only as a rebuildable index over authoritative source records. Redis/Valkey is optional ephemeral coordination, never the source of truth. These are owner-approved Stage 1 decisions, not merely candidates.

AI planning (WS01) and durable workflow execution (WS04) must have separate contracts: the planner proposes steps; the workflow layer owns persisted state, retries, cancellation and recovery. Integration protocols (WS05) never own authorization. Synchronization (WS07) never substitutes for backup/recovery (WS08). WS13–WS16 remain independently gated product tracks and do not block the personal assistant vertical slice by default.

See [Independent Architecture Audit and Optimization Plan](AUDIT_AND_OPTIMIZATION_PLAN.md) for block-by-block alternatives, service-splitting criteria, resource controls and the staged delivery sequence.


## Hybrid Phone + GLAFIRA Server topology

The detailed hybrid design is maintained in [Phone + Server Hybrid Architecture](docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md).

- **Phone tier:** fast UI, small local model where measured viable, intent classification, typed command preparation, short answers, offline assistance, local task queue and personal control surface (including VPN, balance and task status through typed APIs).
- **Optional server tier:** larger Qwen/DeepSeek candidates, complex reasoning, isolated coding agents, separately governed Kadrovik OSINT, B2B workloads, analytics and anti-fraud.
- The phone remains useful without network/server access. Server escalation is selective, visible, consent/policy-controlled and context-minimized.
- This split is logical before it is physical. Begin with modular processes and adapters; do not create microservices solely because a workload is assigned to the server tier.

### Intent and execution boundary

A local classifier may emit versioned typed intent data such as buy_tokens with an amount or check_balance. Schema validation checks intent allow-lists, required fields, types, units and ranges. Confidence is advisory only.

The model/classifier does not execute tools, authorize itself, mutate balances or create permissions. A deterministic policy engine validates the exact action at execution time. Financial side effects require quote/limit checks, exact-action user confirmation, idempotency and the authoritative WS15 ledger boundary. Balance reads use the ledger as source of truth; cached values must show freshness.

### Authority, privacy and resilience

- Keep identity/device revocation, permissions, task lifecycle and WS15 ledger under single authoritative owners.
- Do not send all chat or personal memory to the server; transmit only task-relevant allow-listed context.
- Treat offline queue records as pending commands, not completed authoritative tasks.
- Reconcile after reconnect using stable IDs and idempotency; never last-write-wins financial or permission facts.
- Server-side coding/OSINT workers require isolation, least privilege, quotas, provenance and revocation.
- B2B tenant data remains isolated from personal memory and other tenants.
- See the hybrid architecture document for full request flow, block alternatives, open decisions and acceptance tests.

## GLAFIRA product family: mandatory architecture boundaries

The product is not only Android/mobile plus a server. The complete product family is:

- **GLAFIRA Android / iOS:** mobile user clients.
- **GLAFIRA Desktop:** first-class Windows user application, peer to mobile clients for personal work. It is not the Mother administration tool.
- **GLAFIRA Mother:** the server platform for shared coordination, server-side inference, complex reasoning and approved agents/services.
- **GLAFIRA Mother Console:** a separate Windows desktop administration application for configuring, operating and monitoring GLAFIRA Mother servers.

Keep GLAFIRA Desktop and GLAFIRA Mother Console as separate applications with distinct app identities, user journeys, privilege scopes, release/install boundaries and threat models. Shared UI components and protocol libraries may be reused where appropriate. Mother Console requires privileged admin authentication and auditable actions; being a GLAFIRA Desktop user must not grant server administration rights.

GLAFIRA Mother is the server role/platform, not the Windows GUI. Its host OS and deployment form are open decisions; the Windows Mother Console remotely manages the server. Mobile and Desktop clients must retain appropriate local/offline capabilities when Mother is unreachable.

The next full audit must explicitly include all five deliverables (Android, iOS, Windows GLAFIRA Desktop, GLAFIRA Mother server, Windows GLAFIRA Mother Console) and map WS00–WS16 ownership, shared contracts, dependencies, packaging, update, security and deployment options across them.


## Canonical five-product topology and cross-product contracts

The canonical product boundary is maintained in [Product Topology](docs/architecture/PRODUCT_TOPOLOGY.md). It defines five product groups: GLAFIRA Mobile (Android/iOS), GLAFIRA Desktop (Windows user app), GLAFIRA Mother (server platform), GLAFIRA Mother Console (separate privileged Windows admin app), and GLAFIRA Agent (installable node runtime). This section supersedes any older shorthand that grouped Desktop and Mother Console together or treated Agent only as a Windows UI subcomponent.

The versioned contract responsibilities and task ownership rules are in [Cross-Product Contracts](docs/architecture/CROSS_PRODUCT_CONTRACTS.md). In particular:
- WS01 proposes plans; WS04 owns durable task state, attempts, retries, cancellation and recovery; WS14 selects/validates worker nodes and assignments but does not own a parallel global task lifecycle.
- WS03 owns memory/knowledge semantics, classification, provenance and retention; WS07 owns transport, sync cursors and reconnect/conflict delivery; WS08 owns persistence, backup, restore and restore verification.
- Mother Console is a separate privileged client. GLAFIRA Desktop never inherits its administrative authority.
- Agent executes signed, scoped, expiring manifests under local resource and consent policy; it does not own global task truth, identity authority or ledger balances.

Before Agent implementation, follow [Agent Security and Lifecycle](docs/architecture/AGENT_SECURITY_LIFECYCLE.md). Before claiming recovery or performance readiness, pass [Backup and Restore Verification](docs/architecture/BACKUP_RESTORE_VERIFICATION.md) and [Performance Benchmark Plan](docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md). These documents define evidence gates, not approved technologies or measured results.



## Owner-approved Stage 1 deployment amendment — 2026-12-06

This amendment is the current Stage 1 owner-approved baseline and supersedes earlier candidate-only deployment and storage suggestions in this document where they conflict. The initial physical server is the owner's own computer; it hosts the Python 3.12/FastAPI modular-monolith Mother Core, the logical Bridge/Sync API boundary, PostgreSQL and self-hosted Ollama. No rented server or paid cloud is a Stage 1 dependency. The server OS and hardware are not assumed; they must be inventoried and benchmarked.

Android and Server Desktop are authenticated clients. Server Desktop remains a separate client process even when installed on the server computer. Bridge is a required logical trust/transport boundary inside the modular-monolith deployment, not a mandatory independent microservice. Android separately tracks internet availability and Mother-server reachability and retains its owner-only local credential vault, local settings/notes/drafts, permitted files, OS-authorized phone capabilities and optional local llama.cpp inference when the owner computer is unreachable. These device-local functions never become shared Mother authority.

PostgreSQL is the authoritative server store; SQLite is for device-local cache, drafts, settings and durable outbox. Redis/Valkey is optional transient coordination only. Qwen2.5-14B-Instruct is the primary self-hosted server model, with configurable Qwen coder profiles; the Model Router supports at least two concurrent models when measured host resources permit. External model APIs are disabled by default. The deterministic Core skeleton works without an LLM. Initial recovery targets are RPO ≤24 hours and RTO ≤8 hours, subject to clean restore-drill evidence. See ADR-0001, ADR-0006, ADR-0007 and ADR-0008 for normative detail.

## Five logical architecture planes and owner requirements

The canonical system planes are GLAFIRA Core (brain/policies), Bridge (secure device/server exchange), thin clients (Android/Desktop/iOS), Intelligence Center (models/knowledge/quality evaluation) and Commercial Network (tokens/VPN/billing/B2B). These are logical boundaries, not five mandatory deployable services. Product identities and Mother Console boundaries remain as defined in Product Topology.

Core is authoritative for shared identity, authorization, durable task state and commercial side effects. Bridge transports authenticated, versioned messages but grants no authority. Clients are thin and local-first. Intelligence Center routes model work but model output cannot authorize. Commercial Network owns immutable ledger postings, separate VPN entitlements, billing integration and B2B tenant interfaces, all gated by legal/security/operations decisions.

Owner-provided model profiles, routing tiers, agent permission examples, trace fields, ledger operation types and Kadrovik split are specified in [Architecture Audit 02](docs/architecture/ARCHITECTURE_AUDIT_02_OWNER_REQUIREMENTS_INTEGRATION.md) and machine-readable [Contracts v1](contracts/v1/README.md).


## Owner-provided GLAFIRA / РРС target architecture — 2026-12-04

The authoritative product and technical baseline is consolidated in [GLAFIRA / РРС Target Architecture](docs/architecture/GLAFIRA_RRS_TARGET_ARCHITECTURE.md). It resolves the earlier generic platform options for the target product architecture:

- Python Core is the single source of truth for identity, policy, tasks, AI orchestration, token ledger, VPN entitlement, Kadrovik, backup, audit and metrics.
- GLAFIRA Mother is the server platform; Desktop Mother Console is a separate privileged Tauri v2 + Rust admin application; Desktop Node is a separate least-privilege user node.
- Android production client is Kotlin + Jetpack Compose; Python remains the Core and GitHub Actions bot language.
- FastAPI/OpenAPI is the Core API contract; SSE is the first streaming path; inference runtimes remain separate services.
- Mother and Node must never share privilege boundaries. Clients cannot authorize financial, VPN, trust or dangerous operations.
- Backup and Recovery is P0. Android local inference is optional and resource-governed. The 90-day roadmap and scope freeze are defined in the target architecture document.

This owner-provided baseline supersedes earlier candidate-only wording where the two conflict. It does not imply that the target components have been implemented or that every listed dependency/version is approved. ADR, license, benchmark, security and legal gates remain mandatory for implementation choices.

## Owner-approved Mother governance and operating requirements

The owner-approved GLAFIRA Mother requirements collected in the GLAFIRA AI HUB survey (decisions 1–83, source snapshot 2026-12-04) are integrated here as product and governance requirements for GLAFIRA Open Source. They do not import AI HUB code, dependencies or implementation status. The canonical crosswalk and conflict resolutions are maintained in `docs/governance/OWNER_ARCHITECTURE_BLOCKS_INTEGRATION.md`; detailed enforcement belongs in the existing domain specifications and contracts.

### Mother autonomy and owner authority

- Mother is the continuously available server-side coordinator; closing or powering off a client does not stop server services. Windows Mother Console is the primary owner-facing administration interface; GLAFIRA Desktop remains a separate user application and GLAFIRA Agent remains a separate bounded execution runtime.
- Mother may analyze, plan, coordinate approved agents, execute tasks within granted capabilities, write and test code in assigned workspaces, maintain documentation, monitor systems, and propose architecture or operational improvements. Autonomy never grants new authority.
- The owner alone creates new AI agents. Mother may prepare a proposal, rationale and capability specification, but cannot create even temporary agents.
- Mother proposes agent roles and permission scopes; the owner approves them before activation. Mother may assign work only within the approved roster and current capability grants.
- Mother may temporarily restrict an agent during a security incident to contain a credible threat. Ordinary disablement, permanent revocation or deletion requires owner approval.
- Mother continuously evaluates agents using verifiable task evidence: correctness/quality, reliability, latency/speed, deadline adherence and error frequency/severity. Ratings inform monitoring and proposals; they do not silently change roles, permissions or roster.
- For agent disagreements, Mother first compares evidence, expertise and source reliability; if needed, it requests an independent review. Escalate to the owner when material disagreement remains or the decision crosses an owner-approval boundary.
- The executor's self-check is a pre-submission quality gate, not independent acceptance. Independent testers and deterministic checks retain their separate duties; no worker approves or merges its own work.

### Owner approval and high-impact operations

Owner approval is required for creating agents, approving agent roles/permissions, ordinary agent disablement/removal, launching new projects, material architecture changes, strategic plans, financial commitments, prices and obligations, legally significant submissions, dangerous or irreversible actions, installing/publishing application releases, and expanding external data-sharing categories or service permissions. Approvals must bind to the exact action, arguments, target resources, actor and expiry. A model response, agent role name or prior unrelated approval is never authority.

Mother may prepare documents, calculations, correspondence and proposals for government/legal systems, customers and external channels, but sending, filing, making commitments or taking legally significant action remains subject to the applicable owner approval and jurisdictional controls. Administrators receive only owner-assigned and revocable scopes.

### Memory, offline work and files

- The server-side Mother memory is the authoritative shared-memory source of truth. Devices may keep bounded local caches and offline changes; after reconnection they authenticate, reconcile changes by domain-specific conflict rules, and preserve provenance/history.
- File transfer is a separate capability: files between server, Windows, Android and iOS are transferred manually on request. Do not infer automatic bidirectional file synchronization from shared-memory synchronization.
- Offline capability is a system requirement, but the exact offline feature set is platform- and release-gated. A device may continue only work within its local authority; offline status never grants new permissions, assignments or high-impact approval.
- Voice interaction is a first-class capability target: speech recognition, spoken responses and command execution, with explicit activation by an in-app control or supported headset. Always-on keyword listening is not the default; any optional background mode must be opt-in, time-bounded or explicitly left active, visibly indicate microphone use, be manually stoppable and remain off after reboot.
- Voice identification may supplement personalization and authentication, but must not be the sole factor for critical operations. Require PIN/password or another approved strong factor for important actions.

### Infrastructure, models and resource policy

- Target a self-hosted server as the stable foundation, with free cloud resources considered only as optional backup/extension after privacy, security, availability, portability and license review. No mandatory paid infrastructure, API, model or compute dependency is assumed.
- Mother may place workloads across the owner server, approved local devices and approved free resources according to task needs, privacy, capacity and performance. Resource scheduling cannot override device-owner consent, isolation, quotas or revocation.
- Model routing may select an owner-approved self-hosted model by task and device capability, with a manual override and owner-configurable specializations. External model APIs are disabled by default and require explicit owner enablement plus data-sharing consent, minimization and budget policy. Passwords, secret keys and critical credentials are never disclosed to models.
- Token/GCU and the wider internal economy remain future architecture concerns until their separate legal, economic and scope gates are accepted; these requirements do not expand ADR-0001 v0.1.

### Audit, safety and recovery

- Preserve an append-only, attributable history of material decisions and operations, including rationale, alternatives, actor, approval, affected resources, outcome and rollback/reversal reference. Avoid logging every low-level event indiscriminately; security and operational telemetry remains privacy-classified.
- Assess risk, consequence and reversibility before important operations. Block dangerous or unauthorized operations; request exact owner approval when policy requires it.
- Maintain a knowledge base with source provenance and confidence; verify important claims against independent sources and retain disagreements rather than silently overwriting history.
- Back up code, databases, memory, configurations, documents and agent settings on a schedule and before material changes. The target is two independent copies: the owner's server and a free cloud destination, subject to security and portability review. Verify integrity and perform clean restore drills; a successful upload alone is not proof of recoverability.
- Maintain an isolated test environment, resource monitoring, incident detection, controlled configuration history, signed updates and tested rollback. Installation of new versions remains owner-controlled.

These requirements define target behavior, not current implementation. Each capability must be mapped to an owner, contract, permission boundary, measurable acceptance criteria and implementation evidence before it is represented as available.
