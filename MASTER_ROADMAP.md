# Master Roadmap

**Status: historical roadmap reconciled to owner-approved scope. No dates or delivery commitments.**

## Current owner-approved delivery sequence — ADR-0006

1. **Stage 1:** GLAFIRA Android and GLAFIRA Server Desktop are authenticated clients of one server-hosted GLAFIRA Mother Core. The server owns shared identity, policy, durable task state, memory/data, selected server model runtimes, bot containers and isolated workspaces. Bridge/API is the authenticated transport and synchronization boundary; the server is infrastructure, not a third user-facing app. Neither client hosts a local authoritative Mother Core.
2. **Stage 2:** deliver ordinary GLAFIRA Desktop as a build/profile from the same modular client codebase with server-administration modules excluded, after the Stage 1 contracts and client/server boundary are stable.
3. **Stage 3:** RRS only after GLAFIRA v1.0 acceptance and explicit scope reopening. **RRS is out of scope until v1.0.** WS13–WS16 remain frozen under docs/experimental/rrs and are not active planning or implementation work.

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
After Phase 2, select a minimal vertical slice demonstrating identity, one authenticated client (Android first), one server-hosted Mother workflow, one model path, one tool path, policy enforcement, server-authoritative persistence and audit logging. Server Desktop remains inside the Stage 1 platform boundary and receives its own client acceptance path. Test outage, pending work, reconnection and recovery; client-local persistence is limited to permitted cache, drafts and outbox.

## Phase 4 — Platform expansion
Add clients, providers, integrations and workflows incrementally. Maintain compatibility and migration tests. Measure representative low-resource and desktop hardware.

## Phase 5 — Hardening and release
Independent security and license review; reproducible builds, signed artifacts, update rollback, vulnerability response, documentation and release criteria.

## Gate rule
Do not begin broad implementation because a candidate appears in the catalogue. Each phase requires evidence and a recorded go/no-go decision.

## Optimization path — first usable product

The phase sequence above is refined by the independent architecture audit. The first implementation target is one end-to-end vertical slice, not parallel implementation of all workstreams:

1. Implement Android as the first client flow on the minimum supported device; this sequencing does not defer Server Desktop from the Stage 1 platform boundary.
2. Implement one server-hosted Mother Core process with explicit module/API contracts; Android and Server Desktop are authenticated clients.
3. Connect the approved server model path through a replaceable adapter; bounded Android-local inference remains an optional client capability, not a local Mother Core.
4. Add one read-only tool, then one side-effecting tool guarded by deterministic server authorization and exact-action owner approval.
5. Persist shared task state and privacy-safe audit events in server-authoritative PostgreSQL; client-local storage is limited to permitted cache, drafts and outbox.
6. Back up and restore server-authoritative data and client-local data under separate explicit manifests; verify restoration in automated tests.
7. Exercise client offline mode, server outage, provider timeout, restart, cancellation, duplicate commands, revocation and safe reconnect without local authority failover.
8. Measure startup, peak RAM, storage, battery/network use and task latency on the minimum Android device and the supported Server Desktop profile.

Only after the Stage 1 slice passes should the project add post-MVP memory extensions, voice, MCP/plugin ecosystem and other later capabilities. The Android + Server Desktop client boundary, authenticated Bridge/API, server-hosted Mother and offline queue/reconciliation are Stage 1 requirements under ADR-0005/0006/0007; RRS/distributed workers and B2B remain frozen until v1.0.

**Service-splitting gate:** no module becomes a separately deployed service without an ADR showing a measured scaling, availability, security-isolation, legal-boundary or independent-release need and accounting for the added operational burden.

**No-go conditions:** do not add a dependency or service merely because it appears in the OSS catalogue; do not make cloud inference, telemetry, large model downloads or paid infrastructure mandatory; do not claim performance, accuracy, accessibility or recovery success without reproducible evidence.

See [Independent Architecture Audit and Optimization Plan](AUDIT_AND_OPTIMIZATION_PLAN.md).


## Hybrid Phone + Server delivery track

The [Phone + Server Hybrid Architecture](docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md) refines the roadmap without approving a provider, model size, hosting model or production financial flow. The v0.x scope exclusion for WS13–WS15 in ADR-0001 takes precedence: token balance, purchase, issuance, transfer and settlement flows are deferred and must not be treated as v0.1 implementation or acceptance targets.

1. Define versioned typed intent, task, device identity and permission contracts for the approved non-commercial v0.1 slice.
2. Deliver the Android client UI, deterministic intent router and permitted local presentation/cache/drafts/outbox behavior; shared identity, policy and task authority remain server-side.
3. Add contract tests for the selected non-economic intents, including malformed payloads, unknown intent, ambiguous parameters, low confidence and duplicate requests.
4. Benchmark one small on-device model against deterministic classification on the minimum supported phone; do not choose model size from assumption.
5. Prove one read-only, non-economic Core operation with explicit authoritative/cached freshness semantics.
6. Prove one sandbox side-effect flow unrelated to token purchase or settlement, with explicit user confirmation, idempotency and audit.
7. Deliver authenticated Android and Server Desktop pairing to server-hosted Mother as a Stage 1 boundary, plus one bounded server-only reasoning workflow with selective context transfer and outage/reconnect tests.
8. Add coding agents and other independently governed modules only after their security, privacy, legal and operational gates.
9. Benchmark phone RAM, battery, storage, bandwidth and p50/p95 latency; benchmark server throughput, GPU/RAM, operating cost and failure recovery before splitting services.

**Hybrid go/no-go gates:** airplane-mode usability; intent schema rejection; confidence does not bypass permission; duplicate commands do not duplicate side effects; stale authoritative and cached-fallback data are visibly marked with freshness state; after a failed refresh, verify that cached fallback is clearly labeled as stale and never presented as current; server receives only scoped context; device revocation works; tenant and personal data remain isolated; offline/reconnect does not lose or duplicate tasks; backup restore preserves authoritative state.

**Hosting decision:** server-hosted Mother is the required Stage 1 shared authority; the hosting model remains open for an owner decision (self-hosted, privately operated or another approved arrangement). Do not assume paid cloud resources. Device-local Android presentation and approved offline functions may remain usable without connectivity, but shared identity, policy, durable tasks and server memory require the server.


## Product-family workstream: GLAFIRA Desktop and GLAFIRA Mother

The product scope explicitly includes:
1. **GLAFIRA Android** — Stage 1 mobile client; iOS is a later/frozen platform until its separate acceptance gates.
2. **GLAFIRA Desktop** — Windows client codebase. Stage 1 ships the **Server Desktop** profile with ordinary desktop capabilities plus approved server-administration modules; later ordinary Desktop excludes those admin modules.
3. **GLAFIRA Mother** — server-hosted platform for shared coordination, compute, identity/policy, durable tasks and approved server-side modules.
4. **GLAFIRA Mother Console** — historical product concept; its approved Stage 1 administration functions are integrated into Server Desktop under a separately authenticated administrator session. No separate Console application identity or release is shipped in Stage 1.
5. **GLAFIRA Agent** — separately scoped enrolled execution runtime; not a Stage 1 user-facing application.

Do not collapse GLAFIRA Desktop into Mother Console. The former is a user product; the latter is a privileged server-operations client. Plan separate application identities, privilege models, installers/releases, update channels and acceptance tests while reusing shared contracts where justified.

The next audit must cover the architecture and development options for each product, including Windows UI/runtime/packaging/update alternatives, server host/deployment alternatives, pairing, offline behavior, permissions, backup/restore, resource usage and cost. Map active WS00–WS12 only; WS13–WS16 are frozen and archived until v1.0.


## Updated dependency-aware product sequence

Use the canonical five-product boundaries in [Product Topology](docs/architecture/PRODUCT_TOPOLOGY.md) and contracts in [Cross-Product Contracts](docs/architecture/CROSS_PRODUCT_CONTRACTS.md). The delivery order is:

1. Freeze product boundaries, trust zones, data classification and versioned client/server contracts.
2. Deliver the server-hosted Mother modular monolith with identity/policy, durable WS04 tasks, PostgreSQL authority, model/tool adapters and lifecycle controls.
3. Deliver the Android client first real product flow and the Server Desktop client/admin boundary; prove authenticated Bridge/API pairing, offline behavior and reconciliation for both clients.
4. Add the approved server inference path and optional bounded Android-local inference under their separate resource/license gates.
5. Deliver GLAFIRA Agent only after enrollment, signed manifests, local policy, sandbox, resource caps, revocation and rollback tests pass.
6. Keep Mother Console administration functions within the Server Desktop profile for Stage 1; do not ship a separate Console app.
7. Deliver iOS parity after native accessibility, background execution and secure-storage gates pass.
8. Keep voice and WS13–WS16 frozen until the v1.0 scope gate; do not schedule RRS work before Stage 1 acceptance.
9. Complete production hardening, SBOM, signing, restore drills, load/failure tests and measured SLOs.

The detailed Agent gate, backup restore test plan and benchmark methodology are in [Agent Security and Lifecycle](docs/architecture/AGENT_SECURITY_LIFECYCLE.md), [Backup and Restore Verification](docs/architecture/BACKUP_RESTORE_VERIFICATION.md) and [Performance Benchmark Plan](docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md). No numerical SLO or product framework is approved by this sequence.


## Local AI Runtime v0.1 — revised delivery gate

The first executable milestone within the Android local-inference workstream is the Android single-device slice defined in [Local AI Runtime v0.1](docs/architecture/LOCAL_AI_RUNTIME_V0_1_PLAN.md). It is narrower than the Stage 1 product topology: thin test UI, deterministic local path, replaceable model-runtime adapter, optional bounded local inference, structured client-local state, KeyVault/policy boundary, local resource governor, privacy-safe diagnostics and recovery tests. It does not create a local Mother Core or defer server-hosted Mother and Server Desktop.

Delivery order inside this milestone:
1. Confirm minimum physical Android device, OS version, data classification and acceptance corpus.
2. Approve ADRs for runtime abstraction, first backend spike, local persistence/key strategy and model artifact terms.
3. Implement runtime contract with fake backend and lifecycle/state tests.
4. Benchmark one Android backend candidate on the minimum device; retain a deterministic no-model path.
5. Add resource governor, structured memory and KeyVault boundary.
6. Verify airplane-mode operation, low-memory/thermal/battery behavior, process death/restart, cancellation, backup/restore and privacy telemetry.
7. After the local-inference gate passes, decide only whether to expand the Android local-inference capability. This gate does not defer the Stage 1 Server Desktop client, server-hosted Mother or Bridge/API boundary.

**WS13–WS16 are frozen until v1.0**, not active deferred implementation tracks. Their research is archived under docs/experimental/rrs and must not be used as current planning. Reopening requires Stage 1 acceptance and a new owner-approved ADR. Voice remains outside MVP; synchronization between Android and Server Desktop clients of server-hosted Mother is governed by ADR-0005/0006/0007 and LOCAL_FIRST_SYNC_SEMANTICS.md. A minimal UI shell is allowed to test the Android local-inference slice; advanced UI and framework selection are deferred.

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

> **HISTORICAL / SUPERSEDED for Stage 1 by the owner decision dated 2026-12-05.** This 2026-12-04 baseline records the former Android + Mother Desktop local-core test profile only. Stage 1 is now Android + Server Desktop as authenticated clients of one server-hosted Mother Core. The local Mother Desktop authority, laptop-offline authority and “server later” statements below are audit history, not implementation authorization. Follow ADR-0006/0007 and Product Scope Freeze.

For the current acceptance stage, the concrete test pair is GLAFIRA Android + GLAFIRA Mother Desktop, each with its own local core and SQLite, connected through Bridge. Android remains usable while the laptop is off. There is no third separately deployed GLAFIRA Server application in this test configuration. Tauri 2 + Rust is accepted for Mother Desktop and future Desktop Node. A separately deployed Python/FastAPI/PostgreSQL Core is a later deployment profile and must not be silently introduced into the current test topology. Local/remote model providers and exact model availability remain subject to approved provider policy, license and device evidence. No extra orchestrator, vector database, message broker, client platform or hosted provider is a v0.1 dependency without a new ADR.

WS13–WS16 are frozen until v1.0 and preserved under docs/experimental/rrs/. Their backlog issues are not active assignments. See STATUS.md, Product Scope Freeze and ADR-0006.


## Owner-approved GLAFIRA / РРС 90-day sequence and scope freeze — 2026-12-04

The following 90-day GLAFIRA / РРС proposal is retained as historical material only and is not an active roadmap. **RRS is out of scope until v1.0.** The archived target architecture is not planning authority and does not authorize WS13–WS16 work or financial flows. Its nested “Scope freeze” and “Active first stage” statements are also a 2026-12-04 snapshot and are superseded by the 2026-12-05 Stage 1 server-hosted topology.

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

Do not develop two desktop products or Android/Desktop as equally complete clients at the same time. Prioritize the Stage 1 Android + Server Desktop client flows and server-hosted Mother acceptance gate; keep Mother Console administration within the Server Desktop profile and Desktop Node as a separate future Agent boundary. This 90-day horizon is a planning target, not a delivery guarantee.
