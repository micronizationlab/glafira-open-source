# Subproject Breakdown

**Status: canonical historical WBS; active delivery scope is controlled by STATUS.md, Product Scope Freeze and ADR-0006.** WS13–WS16 are frozen until v1.0. Their WBS entries are retained for traceability only and are not active planning or implementation assignments.

## 00. Project Governance
- **00.01 Architecture governance:** 00.01.01 master architecture; 00.01.02 module interaction rules; 00.01.03 architecture decision records (ADR lifecycle, alternatives, evidence, owner approval).
- **00.02 OSS registry:** 00.02.01 solution discovery; 00.02.02 alternatives comparison; 00.02.03 license review; 00.02.04 accepted/rejected/replaced registry.
- **00.03 Independent audit:** 00.03.01 subproject audits; 00.03.02 system architecture; 00.03.03 security; 00.03.04 licenses; 00.03.05 cost/autonomy.
- **00.04 Development governance:** 00.04.01 task rules; 00.04.02 PR/review/test rules; 00.04.03 versioning; 00.04.04 documentation.
- **00.05 Licensing/publication:** 00.05.01 project license; 00.05.02 third-party licenses; 00.05.03 attribution/provenance; 00.05.04 publication policy.

## 01. AI Core
- **01.01 Orchestration:** planning/decomposition; agent/tool selection; execution sequencing; retries/errors.
- **01.02 Agent system:** registration/lifecycle; roles/capabilities; delegation; result evaluation.
- **01.03 Context:** task context; project context; transfer/compaction; privacy/retention.
- **01.04 Decision quality:** policies; verification; contradiction detection; human approval gates.
- **01.05 Core API:** API; events/messages; provider adapters; compatibility/versioning.

## 02. AI Engines
- **02.01 Local models:** runtime; model storage; resource management; low-resource optimization.
- **02.02 Cloud models:** provider adapters; credential handling; switching; quota/error handling.
- **02.03 Routing:** task selection; fallback; load balancing; cost/privacy policy.
- **02.04 Compatibility:** normalized requests; response normalization; streaming/tool-call compatibility.
- **02.05 Compute:** CPU; GPU/accelerators; distributed inference; capability detection.

## 03. Memory & Knowledge
- **03.01 Personal memory:** short-term; long-term; user-controlled retention/deletion; provenance.
- **03.02 Knowledge base:** ingestion; parsing; indexing; permission-aware search.
- **03.03 RAG:** chunking; embeddings; retrieval/reranking; citations/source validation.
- **03.04 Knowledge graph:** entities/relations; graph queries; temporal history.
- **03.05 Synchronization:** device sync; conflict resolution; export/import; recovery.

## 04. Workflow & Task Management
- **04.01 Tasks:** creation; decomposition; priorities/dependencies; assignment/progress.
- **04.02 Workflow execution:** sequential/parallel execution; retries; durable state; recovery/compensation.
- **04.03 Automation:** triggers; scenarios; scheduler; event rules.
- **04.04 Execution control:** logs; result validation; stuck-task detection; cancellation.

## 05. Integration Hub
- **05.01 APIs/protocols:** REST; WebSocket/streaming; internal events; API gateway.
- **05.02 MCP/tools:** MCP client; MCP server; tool registry; permissions; protocol adapter is not an authorization boundary.
- **05.03 Plugins:** manifest/format; installation/update; isolation; compatibility.
- **05.04 External services:** messengers; mail/calendar; file services; business/app integrations.

## 06. Identity & Security
- **06.01 Identity:** user identity; device registration; trusted devices; session lifecycle.
- **06.02 Authorization:** roles; agent permissions; tool permissions; approval for dangerous actions.
- **06.03 Data protection:** encryption; secrets; local storage protection; key rotation/recovery.
- **06.04 Execution security:** process isolation; prompt-injection defenses; filesystem/network boundaries; audit trail.
- **06.05 Security operations:** threat model; vulnerability management; incident response; security testing.

## 07. Device Bridge & Network
- **07.01 Device communication:** Android–Windows; Android–iOS; Windows–Windows; pairing/trust.
- **07.02 Network:** LAN; internet/remote access; NAT traversal; intermittent links.
- **07.03 Synchronization:** sync contract; messages; files; application state; conflict resolution; platform lifecycle constraints.
- **07.04 Remote control:** command channel; connection monitoring; secure disconnect; user consent.

## 08. Data & Backup
- **08.01 Databases:** structured data; settings; event log; migrations.
- **08.02 File storage:** user files; project files; attachments/media; metadata.
- **08.03 Backup contract:** full/incremental; scheduling; retention; integrity checks; encryption.
- **08.04 Recovery:** device restore; data restore; migration; restore verification.
- **08.05 Remote storage:** provider adapters; synchronization; conflicts; retention/cost controls.
- **08.06 Backup adapters:** candidate-specific integrations; process/CLI packaging and platform support review.

## 09. Client Applications & UI
- **09.01 Android:** interface; background work; permissions; local model/memory integration; APK/AAB packaging.
- **09.02 Windows Desktop Hub:** main UI; agent/device management; diagnostics; settings.
- **09.03 Windows Agent:** system tasks; file access; background processes; sandbox/permissions; native OS integration.
- **09.04 iOS:** interface; platform integrations; sync; platform restrictions; native SwiftUI remains an option if shared UI fails accessibility gates.
- **09.05 Design system:** 09.05.01 brand identity and visual principles; 09.05.02 design tokens and semantic status system; 09.05.03 component contracts (StatusChip, ApprovalCard, TaskCard, AgentCard, ModelBadge, QuotaMeter, MemorySnippet, TraceRow, ErrorBanner, RecoveryBanner, DiagnosticsPanel); 09.05.04 platform adaptation (Android/iOS/Windows Desktop/Windows Agent/web-admin); 09.05.05 accessibility (WCAG 2.2 AA target plus native VoiceOver/TalkBack, focus, reduced motion, Dynamic Type); 09.05.06 design QA and cross-stack spike; 09.05.07 asset provenance and license ledger; 09.05.08 diagnostic privacy and sensitive-action interaction rules.
- **09.06 Shared client logic:** 09.06.01 platform-neutral domain models/use cases; 09.06.02 typed networking and serialization; 09.06.03 state/event lifecycle contracts; 09.06.04 locality/provider/session metadata; 09.06.05 approval request presentation contracts (authoritative policy stays in Core); 09.06.06 platform capability interfaces (secure storage, files, notifications, background execution); 09.06.07 design-token bindings/code generation; 09.06.08 native accessibility and platform-security integration.
- **09.07 Repository/build foundations:** 09.07.01 shared build logic; 09.07.02 reproducible toolchains/version catalogs; 09.07.03 package/application dependency graph; 09.07.04 release artifact configuration.

## 10. Voice & Multimodal
- **10.01 Speech recognition:** recognition contract; Russian; multilingual; offline recognition; command detection; replaceable engine adapters (whisper.cpp candidate).
- **10.02 Speech synthesis:** synthesis contract; Russian voices; multilingual voices; voice profiles; offline synthesis; replaceable engine adapters (Piper candidate).
- **10.03 Audio:** recording; playback; noise processing; realtime audio.
- **10.04 Images/documents:** image understanding; OCR; document extraction; file safety.
- **10.05 Multimodal models:** audio input; image input; mixed input/output; capability routing.
- **10.06 Model and voice assets:** provenance; exact model/voice versions; separate asset licenses; distribution and update policy.

## 11. Observability & Quality
- **11.01 Monitoring:** component health; resource use; network metrics; alerts.
- **11.02 Logging:** system events; agent actions; errors; privacy-safe retention.
- **11.03 Testing:** unit; integration; system/end-to-end; compatibility; accessibility.
- **11.04 Performance:** startup; memory; CPU/GPU; battery/network.
- **11.05 AI quality:** response validation; task completion; regression/evaluation; safety checks.

## 12. Deployment & Lifecycle
- **12.01 Build:** Android; Windows; iOS; shared components.
- **12.02 Installation:** initial setup; configuration; migration; uninstall/data export.
- **12.03 Updates:** version checks; downloads; signature verification; rollback.
- **12.04 Component lifecycle:** install/disable; replace; dependency tracking; compatibility.
- **12.05 Deployment:** local; self-hosted; containers; offline operation.
- **12.06 Repository quality gates:** direct/transitive dependency license scans; asset/model provenance checks; SBOM and reproducible build evidence where feasible.

## 13. External Kadrovik — OSINT Product (B2B/B2C)
- **13.01 Product and lawful-use scope:** customer groups; permitted purposes; prohibited misuse; jurisdiction matrix.
- **13.02 Source registry:** official registries; public records; source terms; API/availability; provenance; source-specific rate limits.
- **13.03 Source adapters:** Maigret and Holehe research candidates; FSSP; Fedresurs; GAS "Pravosudie"; other reviewed public sources. No source is approved for automated collection by listing it here.
- **13.04 Identity/entity resolution:** matching; ambiguity; confidence; human review; false-positive controls.
- **13.05 Evidence and report engine:** provenance; timestamps; freshness; claim/evidence distinction; explainability; corrections and disputes.
- **13.06 Privacy and abuse prevention:** purpose/authority gate; minimization; sensitive-data exclusion; tenant isolation; retention/deletion; audit; anti-doxxing and anti-stalking safeguards.
- **13.07 Commercial service:** service tiers; cost model; approved pricing; token charge/refund integration through WS15 only.
- **13.08 Quality and legal review:** source/legal matrix; accuracy; fairness; abuse tests; customer support and incident handling.

## 14. Internal Kadrovik — Distributed Network Workforce Orchestrator
- **14.01 Node identity and enrollment:** user/device/worker identities; explicit opt-in; key lifecycle; revocation.
- **14.02 Capability and resource registry:** OS/architecture; CPU/GPU/RAM; software; privacy-minimized telemetry; local resource budgets.
- **14.03 Task catalogue and policy:** task schemas; eligibility; data minimization; signed manifests; task limits.
- **14.04 Skill-based scheduler:** 14.04.01 typed capability matching; 14.04.02 Trust Score band gates; 14.04.03 resource/thermal/battery/network budget; 14.04.04 latency/cost/fairness ranking; 14.04.05 stale capability handling.
- **14.05 Worker protocol and lifecycle:** 14.05.01 enrollment-scoped heartbeat; 14.05.02 signed task manifest; 14.05.03 offer/accept/decline; 14.05.04 execute/pause/cancel; 14.05.05 timeout/retry/submit; 14.05.06 replay and idempotency controls.
- **14.06 Result verification:** 14.06.01 deterministic checks; 14.06.02 independent cross-validation; 14.06.03 control-task ground truth; 14.06.04 validator qualification; 14.06.05 false-accept/false-reject measurement.
- **14.07 Anti-fraud and Sybil resistance:** 14.07.01 known-answer controls; 14.07.02 no-answer controls; 14.07.03 behavioral anomaly detection; 14.07.04 collusion/replay/duplicate detection; 14.07.05 confidence-based review and appeals.
- **14.08 Reputation and progression:** 14.08.01 append-only Trust Score event ledger; 14.08.02 reliability/integrity/stability/security dimensions; 14.08.03 bounded score/decay/policy versioning; 14.08.04 access bands/quarantine/reassessment; 14.08.05 XP ledger; 14.08.06 career tiers/qualification; 14.08.07 reason codes/appeals/human review.
- **14.09 Worker security and consent:** sandbox; least privilege; signed tasks; explicit scope; resource caps; privacy-minimized heartbeat; pause/revoke; audit.
- **14.10 Reward event integration:** verified task settlement events to WS15; validator bonus/hold contract; idempotency; disputes/reversals; no direct balance mutation.

## 15. Token Economy and Settlement
- **15.01 Token/credit classification:** legal characterization; jurisdictions; transferability; redemption; consumer disclosures.
- **15.02 Ledger and accounts:** append-only accounting; balances; postings; idempotency; reconciliation; audit.
- **15.03 Issuance policy:** authorized sources; caps; schedules; reward issuance; fraud reversals.
- **15.04 Consumption and sinks:** OSINT service payments; other approved services; burn vs treasury transfer vs provider settlement.
- **15.05 Pricing and unit economics:** service costs; worker rewards; fees/taxes; margins; capacity; token demand and velocity.
- **15.06 Purchases/transfers/refunds:** payment integration; holds; refunds; disputes; chargeback handling; peer transfers only if approved.
- **15.07 Fraud and economic controls:** self-referral; multi-account farming; collusion; wash activity; limits; monitoring.
- **15.08 Security and reconciliation:** signed service events; replay protection; concurrent posting invariants; audit and reporting.
- **15.09 Legal/accounting review:** AML/KYC and payment obligations where applicable; tax; custody; cross-border and consumer rules.

## Repository package mapping

The proposed directory boundaries and package responsibilities are documented in [Repository Layout Proposal](docs/architecture/REPOSITORY_LAYOUT.md). The layout is not an implementation mandate and does not approve any candidate technology.

Key separations:
- speech-to-text and text-to-speech are independent packages;
- synchronization and backup have separate contracts and adapters;
- MCP protocol integration is separate from Core authorization and sandboxing;
- shared client/domain logic is separate from platform UI and native capabilities;
- optional desktop UI and conditional shared UI are not assumed mandatory.

## WBS maintenance rules

Each leaf package has one accountable owner, scope, inputs/outputs, dependencies, acceptance criteria, test evidence and audit status. Split work further when it cannot be estimated, reviewed or tested as one unit. Avoid duplicate ownership and overlapping responsibilities. Create package directories only after the package boundary, owner, contract, tests and acceptance criteria are defined.

### WS14–WS15 data-model work packages

- **14.11 Data model and persistence contract:** 14.11.01 user and verified external-identity lifecycle; 14.11.02 privacy-preserving device enrollment and key rotation; 14.11.03 task schema, protected validation material and lifecycle; 14.11.04 assignment attempts, result storage and independent verification; 14.11.05 Trust Score/XP/task event history and rebuildable projections; 14.11.06 migration, retention, backup/restore and access-policy tests.
- **15.10 Ledger implementation contract:** 15.10.01 account/asset model; 15.10.02 immutable transactions and balanced debit/credit postings; 15.10.03 idempotent WS14/WS13 event intake; 15.10.04 holds, settlement, refunds, disputes and linked reversals; 15.10.05 concurrency, reconciliation and projection rebuild tests.

The provisional schema and invariants are documented in [WS14–WS15 Data Model and PostgreSQL Schema Proposal](docs/experimental/rrs/research/WS14_WS15_DATABASE_SCHEMA.md). These WBS items do not approve PostgreSQL, a token classification or production implementation.


### WS14 consensus and cross-validation work packages

- **14.12 Consensus and adjudication:** 14.12.01 task-class verification policy (majority/weighted/expert); 14.12.02 normalized answer/equivalence contracts; 14.12.03 immutable consensus rounds and vote provenance; 14.12.04 validator independence, conflict and collusion controls; 14.12.05 confidence calibration and benchmark evaluation; 14.12.06 ambiguous-result escalation, human review and appeals; 14.12.07 anomaly corroboration and false-positive controls.
- **15.11 Consensus reward settlement:** 15.11.01 signed idempotent WS14 consensus events; 15.11.02 optional base/consensus/expert reward policy; 15.11.03 refundable expert holds and release/forfeit/dispute lifecycle; 15.11.04 double-entry settlement, reconciliation and reversal tests.

These packages do not approve majority thresholds, consensus task coverage, reward amounts, expert stakes or accuracy guarantees. See the [consensus schema and policy proposal](docs/experimental/rrs/research/WS14_WS15_DATABASE_SCHEMA.md).


## 16. Kadrovik B2B Campaign Platform

- **16.01 Tenant onboarding and access:** 16.01.01 business identity/representative verification; 16.01.02 tenant isolation and RBAC; 16.01.03 scoped API keys, rotation and revocation; 16.01.04 quotas, audit and abuse controls.
- **16.02 Campaign builder and intake:** 16.02.01 visual campaign builder; 16.02.02 CSV/JSON import and preview; 16.02.03 versioned API contract; 16.02.04 schema validation, malware/content checks, deduplication and idempotency.
- **16.03 Quotes and budget reservation:** 16.03.01 approved price/reward policy references; 16.03.02 quote and budget cap; 16.03.03 WS15 reservation/hold; 16.03.04 settlement, unused reserve release, refunds and disputes; 16.03.05 payment-provider/legal review.
- **16.04 WS14 campaign execution integration:** 16.04.01 task decomposition; 16.04.02 task-class/validation policy mapping; 16.04.03 priority/fairness/capacity controls; 16.04.04 retry and ambiguous-result handling.
- **16.05 Live dashboard and reporting:** 16.05.01 progress/status definitions; 16.05.02 throughput and queue metrics; 16.05.03 calibrated quality metrics; 16.05.04 privacy-safe coarse geographic aggregation; 16.05.05 budget and settlement projection.
- **16.06 Results and webhooks:** 16.06.01 CSV/JSON export; 16.06.02 scoped result API; 16.06.03 signed versioned webhook events; 16.06.04 durable outbox, retries, deduplication and delivery console; 16.06.05 SSRF/egress defenses and endpoint rotation.
- **16.07 Quality evidence and sensitive-data governance:** 16.07.01 quality report provenance; 16.07.02 benchmark/calibration evidence; 16.07.03 sensitive-data eligibility gate; 16.07.04 retention/deletion and incident response; 16.07.05 legal/security review and customer claim approval.
- **16.08 Reliability and commercial validation:** 16.08.01 load/backpressure/failure recovery; 16.08.02 cost-per-verified-result model; 16.08.03 pilot SLOs and capacity evidence; 16.08.04 owner ADRs for stack, payments and custody.

WS16 is a proposed customer-facing layer. It does not approve token rates, token/fiat conversion, escrow custody, payment rails, accuracy guarantees, throughput claims or a queue/runtime technology. See [WS16 B2B Campaign Platform](docs/experimental/rrs/research/WS16_KADROVIK_B2B.md).


## Canonical product boundaries and non-overlapping WS ownership

Use [Product Topology](docs/architecture/PRODUCT_TOPOLOGY.md) as the authoritative five-product map and [Cross-Product Contracts](docs/architecture/CROSS_PRODUCT_CONTRACTS.md) for shared interfaces.

- **WS01 AI Core:** plan/decompose/propose. It does not own persisted task status, retries, cancellation, worker leases or global completion.
- **WS04 Workflow & Task Management:** sole owner of durable task lifecycle, attempts, dependencies, retries, cancellation, timeout/unknown-outcome reconciliation and recovery.
- **WS14 Internal Kadrovik:** owns opt-in worker enrollment, capability/resource eligibility, scheduling/assignment, verification and reputation. Assignments are WS04 task attempts; WS14 does not create a second task state machine.
- **WS03 Memory & Knowledge:** owns memory semantics, classification, provenance, retrieval, retention and deletion. It does not own network synchronization protocol.
- **WS07 Device Bridge & Network:** owns pairing, authenticated transport, sync cursors, change delivery, reconnect and conflict metadata. It does not own backup/restore.
- **WS08 Data & Backup:** owns persistence/migrations, backup manifest, encryption, retention, integrity, restore and restore verification. It does not own continuous sync or memory semantics.

### WS09 product application work packages

- **09.08 GLAFIRA Mother Console:** separate privileged Windows admin application; admin identity/session, dedicated admin API client, Mother configuration/monitoring, backup/restore operations, Agent inventory/revocation, signed installer/update channel and privileged-action audit. It is not the Desktop app with extra buttons.
- **09.09 GLAFIRA Agent:** installable node runtime with platform-neutral protocol plus separately reviewed OS adapters (Windows and Linux/server targets only when approved); node identity, signed manifests, sandbox, resource/consent enforcement, pause/revoke, update/rollback and headless observability. It is not the Mother server or the Mother Console.
- **09.10 GLAFIRA Desktop:** Windows user application, separate identity and release channel; no implicit Mother administration privileges.
- **09.11 GLAFIRA Mobile:** Android/iOS user clients with platform-specific secure storage, background and accessibility behavior.

These work packages do not approve platform support or frameworks. See [Agent Security and Lifecycle](docs/architecture/AGENT_SECURITY_LIFECYCLE.md) for Agent acceptance tests.


## Additional work packages from the follow-up architecture review

These additions clarify ownership without creating new workstreams or independently deployed services.

- **02.01.05 Model Runtime Abstraction:** backend-neutral capability discovery, artifact verification, load/run/stream/cancel/unload lifecycle, health/error states and adapter contract. llama.cpp, ONNX Runtime, MLX/Core ML and other engines remain candidates pending ADR and target-specific benchmarks.
- **02.01.06 Local Resource Governor:** memory/CPU/thermal/battery/storage/foreground-state inputs; deterministic allow/degrade/defer/reject/unload decisions; concurrency, context and cache budgets. Android/iOS/Windows OS APIs are platform adapters, not the policy authority.
- **03.01.06 Structured local memory baseline:** schema/versioning, provenance, retention/deletion and deterministic full-text search. Vector indexes, if later approved, are derived and rebuildable.
- **06.03.05 KeyVault contract:** key creation/use/rotation/revocation and platform-backed secure storage; raw key bytes are not exposed to business modules. Android Keystore and Apple secure-storage capabilities require platform ADRs.
- **07.03.01 Sync consistency contract:** change identity/order, causal metadata, conflict classes, tombstones, replay/idempotency and reconnect reconciliation. WS07 owns protocol/transport semantics; WS03 owns memory meaning; WS08 owns persistence/backup. Do not select CRDT or last-write-wins before domain conflict analysis.
- **11.04 Privacy-graded telemetry:** data classes T0–T4, default content exclusion, consented diagnostic capture, redaction, retention/deletion and leak tests per PRIVACY_TELEMETRY_SPEC.md.
- **12.05 Model artifact supply chain:** exact model revision/hash, tokenizer/config/adapter/quantization provenance, license/usage terms, distribution mode and re-review triggers, linked to MODEL_LICENSE_LEDGER.md.

### First delivery slice estimate

The Android v0.1 vertical slice is estimated at 36–59 engineering person-days under the assumptions and exclusions in LOCAL_AI_RUNTIME_V0_1_PLAN.md, plus a 20–30% planning reserve for native/device/OS lifecycle rework. This is a rough-order-of-magnitude estimate, not a schedule or commitment. Re-estimate after hardware, model artifact and staffing are approved.


## Follow-up audit 01 — WBS additions and MVP gates

- **01.06 Core authority services:** user/account identity integration, device registry/enrollment/revocation, session/access grants and authoritative service API. WS06 owns identity/policy; Mother hosts the modular service boundary.
- **04.06 Android-to-Core request journey:** authenticated request, task lifecycle, idempotency, unknown-outcome reconciliation and server-state freshness.
- **05.06 Tool execution control:** allowlist/version registry, typed tool requests, execution-time authorization, sandbox profiles, budgets, approval, dry-run and result validation.
- **06.04 Identity domain separation:** user, device, session, wallet reference, VPN entitlement/profile and agent role/capability as distinct resources and scopes.
- **06.05 Independent reviewer controls:** deterministic policy/schema/PII/budget/source checks; model-based review is supplementary and cannot authorize side effects.
- **08.06 P0 recovery controls:** consented export, secret lifecycle, restore audit, isolated restore and ledger invariant verification.
- **09.06 Android MVP client:** enrollment/status/one request journey; local inference is optional and separately gated; chat, VPN and network service lifecycle must not be coupled into one fragile process.
- **11.05 Trace and audit contract:** trace correlation, actor/device/task/tool references, input/output hashes, policy/reviewer decision, latency and model/runtime metadata; exclude raw content/secrets.
- **13.01 Kadrovik.External boundary:** separate legal basis, source policy, retention, user-rights and abuse review.
- **14.01 Kadrovik.Internal boundary:** trust evidence, task eligibility/routing, verification, quarantine recommendation; no direct identity, task-lifecycle or ledger authority.
- **15.01 Token ledger invariants:** append-only postings, idempotency, accounting invariants, reversals, projections and reward evidence; implementation only after legal/product approval.
- **15.02 VPN entitlement contract:** separate entitlement, device binding, quota/expiry, profile issuance/revocation and key lifecycle; implementation only after security/legal/operations approval.

The single proposed product journey is Android enrollment → Mother authority → one policy-checked request/task → auditable status. Token purchase, VPN activation and internal node rewards are later gated extensions, not assumed launch prerequisites. See ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md.



## Owner requirements WBS additions — Contracts, Intelligence and Commercial Network

- **01.06 Core policy enforcement:** per-call scopes; exact-action approvals; agent capability manifests; deny-by-default tests; audit of denied/expired/revoked calls.
- **02.06 Intelligence Center model router:** task classification; Android local profiles; server quantized/full/LoRA tiers; optional external API consent/egress; model registry/license ledger; quality evaluation.
- **02.07 Model quality harness:** structured JSON schema compliance; Russian-language tasks; code/general/reasoning evaluation; latency/RAM/thermal/battery/cost; route fallback and local-only tests.
- **05.07 Contracts v1:** OpenAPI; JSON Schema; compatibility fixtures; Kotlin/Swift/C# generation ADR; deterministic SDK generation, compile and drift checks.
- **06.08 Agent least-privilege matrix:** VPN, OSINT, Procurement and Code agent scopes, explicit denies, expiry/revocation and execution-time authorization.
- **07.05 Bridge security contract:** authenticated device/server exchange, versioned envelopes, replay/idempotency and no authority transfer through transport.
- **11.05 Trace/Audit v1:** required trace fields, scoped pseudonymous IDs, hashes, separate policy/reviewer decisions, inference token usage distinct from ledger postings.
- **13.02 Kadrovik.External:** OSINT, candidate/company reports, B2B API, source provenance, lawful-purpose gate, correction/contest and legal disclaimers.
- **14.02 Kadrovik.Internal:** trust score/reputation, device routing, honeypot, task assignment, anti-fraud, calibration and appeals.
- **15.03 Ledger concurrency:** append-only postings, unique idempotency, atomic balanced operations, concurrent-spend race tests and projection rebuild.

Generated SDK output directories are created only by the pinned generator after the generator ADR and consumer build integration exist; do not commit empty directories or manually edited generated DTOs.


## v0.x scope register

**WS13–WS16 are frozen until v1.0 and outside active scope.** WBS entries remain only as historical decomposition; research is under docs/experimental/rrs/. Backlog issues #16, #17 and #18 must not be assigned or advanced before the Stage 1 acceptance gate and a new owner-approved ADR. STATUS.md and Product Scope Freeze are authoritative.


## WS17 — Микронизация (Micronization.Lab)

**Статус:** отдельный бизнес-подпроект экосистемы, зарегистрирован по прямому решению владельца 2026-12-11. Не входит в Stage 1 GLAFIRA Core и не является продолжением WS13–WS16.

- **17.01 Корпоративная и IP-основа:** права ИП на оборудование, технологию, патентные материалы, ТУ, товарные знаки, результаты испытаний и договорную документацию; разграничение активов ИП и ликвидированного ООО.
- **17.02 Доказательная база:** гранулометрия по каждому материалу и партии; протоколы безопасности; публикации; прослеживаемость методик, лабораторий и исходных документов; закрытие пробелов по янтарю, чаге и весёлке.
- **17.03 Производство и экономика:** режимы и кривые производительности по целевому D50; энергопотребление; CAPEX/OPEX; доступная электрическая мощность; себестоимость и unit economics.
- **17.04 Регуляторика и качество:** отдельные требования для косметики, пищевого сырья, БАД и фармацевтических R&D-услуг; декларации, маркировка, допустимые claims, качество и контроль партий.
- **17.05 Продажи и коммерческие пилоты:** фарм-R&D, НИИ, косметические производители и B2B-ингредиенты; актуальные офферы, прайс, воронка продаж и оплачиваемые пилоты.
- **17.06 Продуктовый портфель:** янтарь, чага, грибы, водоросли, NMN, транс-ресвератрол и иные ингредиенты; допуск SKU к продаже только после подтверждения состава, качества и регуляторного статуса.
- **17.07 Цифровые процессы и интеграции:** CRM, лиды, коммерческие предложения, заказы, партии, лабораторные документы и рекламации; интеграции с GLAFIRA, Token и Kadrovik — только через отдельные согласованные контракты и решения.
- **17.08 Шунгит — коммерческая оценка и квалификация:** идентификация источников и партий; анализ состава/гранулометрии; экономика на час установки; tolling и собственный продукт; каналы продаж для антистатических/проводящих покрытий, специальных красок и компаундов; пилоты и release gates. Шунгит остаётся отдельным кандидатом и не меняет основной приоритет WS17 по сухой органике/фармацевтическому R&D. См. [досье WS17.08](docs/products/micronization/shungite/COMMERCIAL_ANALYSIS.md).

**Граница:** WS17 — самостоятельное направление ИП Корчагин В.В. Его регистрация не меняет Stage 1, ADR-0010–ADR-0016, Product Scope Freeze или статус WS13–WS16; не разрешает внедрение производственных функций в Core и не создаёт автоматического обмена данными/деньгами/полномочиями с другими продуктами. Полный charter: [WS17 — Микронизация](docs/products/micronization/README.md).

**Правило доказательности:** подтверждённые факты, оценки, гипотезы и пункты проверки маркируются раздельно. Доклинические результаты не представляются как клиническая эффективность; характеристики одного материала не переносятся на другой; истёкшие или оформленные на ликвидированное лицо документы не считаются действующими.
