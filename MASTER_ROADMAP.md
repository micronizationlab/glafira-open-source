# Master Roadmap

**Status: historical roadmap reconciled to owner-approved scope. No dates or delivery commitments.**

## Current owner-approved delivery sequence — ADR-0006

1. Stage 1: GLAFIRA Android + GLAFIRA Mother Desktop, each with its own local core/SQLite, connected through Bridge; prove offline operation, queue/reconnect and acceptance. No third separately deployed server is part of this test configuration.
2. Stage 2: expand and stabilize Mother Desktop/Core after Stage 1 acceptance.
3. Stage 3: RRS only after Stage 1 acceptance and explicit v1.0 scope reopening. **RRS is out of scope until v1.0.** WS13–WS16 are frozen under docs/experimental/rrs and are not active planning or implementation work.

This sequence and [Product Scope Freeze](docs/architecture/PRODUCT_SCOPE_FREEZE.md) supersede older Android-only, server-first and RRS scheduling language elsewhere in this historical roadmap. The remaining sections are retained as background/proposals only where consistent with ADR-0005 and ADR-0006.

## Phase 0 — Scope and governance
Confirm boundaries, goals, platforms, non-goals, contribution rules and measurable acceptance criteria.

## Phase 1 — Independent audit
Audit decomposition and missing capabilities; compare OSS alternatives; verify exact licenses, dependencies, maintenance, security and platform support; model threats and data flows; estimate resource needs and total cost.

## Phase 2 — Architecture decisions
Define service boundaries, API contracts, event formats and data ownership. Choose deployment profiles. Approve only components with evidence and replacement strategies. Publish architecture decision records.

## Frozen RRS archive — WS13–WS16

WS13–WS16 are out of active scope until v1.0. Their specifications are preserved under docs/experimental/rrs for historical reference only. Do not schedule their legal, product, technical or implementation planning before Stage 1 acceptance and a new owner-approved ADR. If reopened later, they require separate legal, privacy, abuse, security, economic and operational gates.

## Phase 3 — Minimal end-to-end prototype
After Phase 2, select a minimal vertical slice demonstrating identity, one client, one model path, one tool path, policy enforcement, persistence and audit logging. Test failure, offline and recovery behavior.

## Phase 4 — Platform expansion
Add clients, providers, integrations and workflows incrementally. Maintain compatibility and migration tests. Measure representative low-resource and desktop hardware.

## Phase 5 — Hardening and release
Independent security and license review; reproducible builds, signed artifacts, update rollback, vulnerability response, documentation and release criteria.

## Gate rule
Do not begin broad implementation because a candidate appears in the catalogue. Each phase requires evidence and a recorded go/no-go decision.

## Optimization path — first usable product

The phase sequence above is refined by the independent architecture audit. The first implementation target is one end-to-end vertical slice, not parallel implementation of all workstreams:

1. Select the first client and minimum device profile.
2. Implement one local Core process with explicit module contracts.
3. Connect one model provider through a replaceable adapter.
4. Add one read-only tool, then one side-effecting tool guarded by deterministic authorization and exact-action owner approval.
5. Persist task state and privacy-safe audit events locally.
6. Export, back up and restore the data; verify restoration in an automated test.
7. Exercise offline mode, provider timeout, restart, cancellation, duplicate commands and permission revocation.
8. Measure startup, peak RAM, storage, battery/network use and task latency on the minimum supported device.

Only after the Stage 1 slice passes should the project add post-MVP memory extensions, voice, MCP/plugin ecosystem and other later capabilities. The current Android + Mother Desktop Bridge, offline queue and synchronization acceptance are already in Stage 1 under ADR-0005/0006; RRS/distributed workers and B2B remain frozen until v1.0.

**Service-splitting gate:** no module becomes a separately deployed service without an ADR showing a measured scaling, availability, security-isolation, legal-boundary or independent-release need and accounting for the added operational burden.

**No-go conditions:** do not add a dependency or service merely because it appears in the OSS catalogue; do not make cloud inference, telemetry, large model downloads or paid infrastructure mandatory; do not claim performance, accuracy, accessibility or recovery success without reproducible evidence.

See [Independent Architecture Audit and Optimization Plan](AUDIT_AND_OPTIMIZATION_PLAN.md).


## Hybrid Phone + Server delivery track

The [Phone + Server Hybrid Architecture](docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md) refines the roadmap without approving a provider, model size, hosting model or production financial flow. The v0.x scope exclusion for WS13–WS15 in ADR-0001 takes precedence: token balance, purchase, issuance, transfer and settlement flows are deferred and must not be treated as v0.1 implementation or acceptance targets.

1. Define versioned typed intent, task, device identity and permission contracts for the approved non-commercial v0.1 slice.
2. Deliver Android local-first UI, offline state and deterministic intent router.
3. Add contract tests for the selected non-economic intents, including malformed payloads, unknown intent, ambiguous parameters, low confidence and duplicate requests.
4. Benchmark one small on-device model against deterministic classification on the minimum supported phone; do not choose model size from assumption.
5. Prove one read-only, non-economic Core operation with explicit authoritative/cached freshness semantics.
6. Prove one sandbox side-effect flow unrelated to token purchase or settlement, with explicit user confirmation, idempotency and audit.
7. Add optional authenticated server pairing and one server-only reasoning workflow, with selective context transfer and outage/reconnect tests.
8. Add coding agents and other independently governed modules only after their security, privacy, legal and operational gates.
9. Benchmark phone RAM, battery, storage, bandwidth and p50/p95 latency; benchmark server throughput, GPU/RAM, operating cost and failure recovery before splitting services.

**Hybrid go/no-go gates:** airplane-mode usability; intent schema rejection; confidence does not bypass permission; duplicate commands do not duplicate side effects; stale authoritative and cached-fallback data are visibly marked with freshness state; after a failed refresh, verify that cached fallback is clearly labeled as stale and never presented as current; server receives only scoped context; device revocation works; tenant and personal data remain isolated; offline/reconnect does not lose or duplicate tasks; backup restore preserves authoritative state.

**Hosting decision:** GLAFIRA Server is a logical role. The owner must decide whether it is self-hosted, privately operated, optionally hosted, or a combination. Do not assume paid cloud resources or make server access mandatory for core phone features.


## Product-family workstream: GLAFIRA Desktop and GLAFIRA Mother

The product scope explicitly includes:
1. GLAFIRA Android and GLAFIRA iOS — mobile user clients.
2. GLAFIRA Desktop — Windows user-facing desktop application.
3. GLAFIRA Mother — server platform for shared coordination, compute and approved server-side modules.
4. GLAFIRA Mother Console — separate Windows desktop application for administration and operation of the Mother server.

Do not collapse GLAFIRA Desktop into Mother Console. The former is a user product; the latter is a privileged server-operations client. Plan separate application identities, privilege models, installers/releases, update channels and acceptance tests while reusing shared contracts where justified.

The next audit must cover the architecture and development options for each product, including Windows UI/runtime/packaging/update alternatives, server host/deployment alternatives, pairing, offline behavior, permissions, backup/restore, resource usage and cost. Map active WS00–WS12 only; WS13–WS16 are frozen and archived until v1.0.


## Updated dependency-aware product sequence

Use the canonical five-product boundaries in [Product Topology](docs/architecture/PRODUCT_TOPOLOGY.md) and contracts in [Cross-Product Contracts](docs/architecture/CROSS_PRODUCT_CONTRACTS.md). The delivery order is:

1. Freeze product boundaries, trust zones, data classification and versioned contracts.
2. Deliver Android local-first vertical slice with deterministic core and local persistence; model remains optional.
3. Deliver Windows Desktop as a separate user client and prove Mobile/Desktop pairing.
4. Deliver Mother modular-monolith server, durable WS04 tasks, identity/policy and one optional server inference path.
5. Deliver GLAFIRA Agent only after enrollment, signed manifests, local policy, sandbox, resource caps, revocation and rollback tests pass.
6. Deliver Mother Console as a separate privileged Windows app after the admin API, admin identity and audit model exist.
7. Deliver iOS parity after native accessibility, background execution and secure-storage gates pass.
8. Keep voice and WS13–WS16 frozen until the v1.0 scope gate; do not schedule RRS work before Stage 1 acceptance.
9. Complete production hardening, SBOM, signing, restore drills, load/failure tests and measured SLOs.

The detailed Agent gate, backup restore test plan and benchmark methodology are in [Agent Security and Lifecycle](docs/architecture/AGENT_SECURITY_LIFECYCLE.md), [Backup and Restore Verification](docs/architecture/BACKUP_RESTORE_VERIFICATION.md) and [Performance Benchmark Plan](docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md). No numerical SLO or product framework is approved by this sequence.


## Local AI Runtime v0.1 — revised delivery gate

The first executable milestone is the Android single-device vertical slice defined in [Local AI Runtime v0.1](docs/architecture/LOCAL_AI_RUNTIME_V0_1_PLAN.md). It is deliberately narrower than the five-product target: thin test UI, deterministic local path, replaceable model-runtime adapter, optional local inference, structured memory, KeyVault/policy boundary, local resource governor, privacy-safe diagnostics and recovery tests.

Delivery order inside this milestone:
1. Confirm minimum physical Android device, OS version, data classification and acceptance corpus.
2. Approve ADRs for runtime abstraction, first backend spike, local persistence/key strategy and model artifact terms.
3. Implement runtime contract with fake backend and lifecycle/state tests.
4. Benchmark one Android backend candidate on the minimum device; retain a deterministic no-model path.
5. Add resource governor, structured memory and KeyVault boundary.
6. Verify airplane-mode operation, low-memory/thermal/battery behavior, process death/restart, cancellation, backup/restore and privacy telemetry.
7. Only after the gate passes, decide whether to expand UI, add a second platform or begin multi-device sync.

**WS13–WS16 are frozen until v1.0**, not active deferred implementation tracks. Their research is archived under docs/experimental/rrs and must not be used as current planning. Reopening requires Stage 1 acceptance and a new owner-approved ADR. Voice remains outside MVP; synchronization and the Android + Mother Desktop test pair are governed by ADR-0005/0006. A minimal UI shell is allowed to test the vertical slice; advanced UI and framework selection are deferred.

The external review's under-5-second cold interactive target and zero observed offline crashes are provisional hypotheses. Baseline them on named hardware before the owner approves numeric SLOs.


## Follow-up audit 01 — Android-led network vertical slice

This section reconciles the product-level MVP with the previously defined Local AI Runtime v0.1. The 36–59 person-day estimate remains scoped to local inference capability only; it is not an estimate for Android + Mother/Core + identity + tasks + ledger + VPN.

The recommended product journey is Android enrollment → authoritative Mother identity/device status → one policy-checked assistant/task request → auditable response/status. Local inference is an optional WS02 capability, not the only MVP. Token and VPN flows are gated prototypes until legal, payment, security and operations reviews are approved.

Delivery gates:
1. Mother authority skeleton: identity/device/session, enrollment/revocation, heartbeat, versioned contracts, task lifecycle and audit.
2. Android alpha: enrollment/status/request path, deterministic offline shell, optional measured local inference.
3. Ledger/VPN entitlement prototype: immutable ledger postings and separate entitlement object; sandbox payment only.
4. Internal Kadrovik: trust evidence, bounded task routing, verification and quarantine/manual review.
5. Production rollout: only after payment/VPN/legal/privacy/security/support/operations gates.

The owner-supplied 60–90 day horizon is a planning constraint, not a delivery commitment. Re-estimate after remaining audit files, staffing, hardware and dependency confirmation. iOS, voice, specialist personas, external OSINT, broad B2B UI, public compute and mass microtask rewards remain implementation-frozen.

See [Architecture Audit 01 — Platform Boundaries and MVP Reconciliation](docs/architecture/ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md). This follow-up modifies the product-level MVP sequence; it does not invalidate the runtime abstraction, resource governor, privacy or Android benchmark requirements in LOCAL_AI_RUNTIME_V0_1_PLAN.md.



## Owner requirements integration — architecture and implementation sequence

Use the five logical planes in Product Topology. First make Contracts v1 executable (schemas, OpenAPI draft, compatibility tests and ADR for generation), then implement Core policy and concurrency-safe ledger foundations, then Android local intent routing and model profile benchmarks. In parallel, specify Internal Kadrovik evidence/reputation and External Kadrovik legal/data boundary without coupling their data domains.

Model routing target: small → Android local; medium → server quantized; heavy → server full or evaluated LoRA; optional external Premium/special API only with explicit consent. Android Qwen profiles and server coding/general/reasoning candidates are listed in Architecture Audit 02. Do not select exact production model artifacts or server hardware without license, quality, resource and cost evidence.

Agent least-privilege tests, Trace/Audit schema validation, ledger race/replay/concurrency tests, backup/restore and no-egress local-only tests are release gates. Do not mark these capabilities implemented merely because the architecture and schemas are merged.


## Owner-approved v0.1 baseline — 2026-12-04

For the current acceptance stage, the concrete test pair is GLAFIRA Android + GLAFIRA Mother Desktop, each with its own local core and SQLite, connected through Bridge. Android remains usable while the laptop is off. There is no third separately deployed GLAFIRA Server application in this test configuration. Tauri 2 + Rust is accepted for Mother Desktop and future Desktop Node. A separately deployed Python/FastAPI/PostgreSQL Core is a later deployment profile and must not be silently introduced into the current test topology. Local/remote model providers and exact model availability remain subject to approved provider policy, license and device evidence. No extra orchestrator, vector database, message broker, client platform or hosted provider is a v0.1 dependency without a new ADR.

WS13–WS16 are frozen until v1.0 and preserved under docs/experimental/rrs/. Their backlog issues are not active assignments. See STATUS.md, Product Scope Freeze and ADR-0006.


## Owner-approved GLAFIRA / РРС 90-day sequence and scope freeze — 2026-12-04

The following 90-day GLAFIRA / РРС proposal is retained as historical material only and is not an active roadmap. **RRS is out of scope until v1.0.** The archived target architecture is not planning authority and does not authorize WS13–WS16 work or financial flows.

1. **Days 1–15:** confirm the v0.1 scope and definition of done; complete Core/Android contracts, security boundaries and resource budgets. Research-only work on Token and Kadrovik remains outside implementation scope.
2. **Days 16–30:** implement the Python Core foundation for users/devices, enrollment and revocation, task lifecycle, permissions, audit events and backup snapshot schema. Do not add ledger, payment or VPN-entitlement flows to v0.1.
3. **Days 31–45:** deliver the Android shell, local intent routing, structured output, offline behavior, resource governor and restore path. No payment sandbox or token-balance workflow is part of v0.1.
4. **Days 46–60:** add authenticated Android ↔ Core pairing and one bounded server workflow; Desktop/Mother Console work follows only the accepted client sequencing and does not displace Android/Core gates.
5. **Days 61–75:** harden task idempotency, permission revocation, backup/restore, privacy and failure recovery; measure phone/server resource and latency budgets.
6. **Days 76–90:** conduct a closed validation phase only if the v0.1 acceptance gates pass. No user-count, payment, token-economy or B2B launch target is implied.

### Scope freeze

- **Active first stage:** GLAFIRA Android + GLAFIRA Mother Desktop, Bridge, two local cores/SQLite stores, offline operation, durable queue/reconnect, memory/task/security requirements, privacy, backup/restore and acceptance evidence. This does not assert implementation is complete.
- **Frozen until v1.0:** WS13–WS16, including Token Ledger/economy, Kadrovik.Internal/External, workforce/network execution and B2B campaign flows. No implementation or active planning before Stage 1 acceptance and a new owner-approved ADR.
- **Deferred/frozen:** token issuance, purchase, transfer, balance and settlement; VPN entitlement tied to token spend; external OSINT; broad B2B; iOS and voice; specialist personas and other capabilities listed as frozen in their respective accepted decisions.

Do not develop two desktop products or Android/Desktop as equally complete clients at the same time. Prioritize the Android + Mother Desktop acceptance gate; keep Mother Console as a distinct administrative control plane and Desktop Node as a separate future product/agent boundary. This 90-day horizon is a planning target, not a delivery guarantee.
