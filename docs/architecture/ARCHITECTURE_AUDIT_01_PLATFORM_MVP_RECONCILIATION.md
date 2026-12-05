# Architecture Audit 01 — Platform Boundaries, MVP and Reconciliation

**Source:** first owner-supplied follow-up architecture audit, 2026-12-03.
**Status:** integrated review and proposed sequencing. Later accepted ADRs supersede earlier candidate-only statements where they explicitly decide the v0.1 stack/model or client boundary; implementation and production gates remain pending.

## 1. Executive result

The audit reinforces existing decisions: contract-first boundaries, centralized authorization, independent tool execution policy, least privilege, auditability, backup/restore evidence and staged delivery. It also proposes a product MVP that conflicts with the Local AI Runtime v0.1 gate already merged in PR #20.

Do not silently replace one with the other. Recommended reconciliation: one Android-led network vertical slice, with Android as the first user client; Mother/Core authoritative for identity, device enrollment, tasks, trust policy, ledger and VPN entitlements; Bridge as authenticated transport; local inference as an optional bounded capability behind WS02; Kadrovik.Internal as a later trust/scheduling capability; Desktop/Agent, iOS, Voice, external Kadrovik/OSINT and specialist roles deferred.

This makes the product proof Android + Core rather than a standalone local-inference demonstration. The local runtime contract, resource governor and benchmark suite remain valid and independently testable. Owner approval is required before implementation commitments.

## 2. Reconciled authority model

The rule “Core + server policies are the source of truth” applies to shared/network authority, not every byte of personal data.

| Domain | Authority | Client behavior |
|---|---|---|
| User identity/account | WS06 identity service in Mother | Collect input and display verified state; never self-assert identity |
| Device registry/enrollment/revocation | Mother/WS06 | Hold scoped credentials; report heartbeat/capability |
| Session/access grants | Mother/WS06; short-lived local cache only | Present/refresh credentials; enforce expiry and local lock |
| Global task state/assignments | Mother/WS04 | Submit requests, execute only authorized local work, display server state |
| Trust score/anti-fraud decisions | Mother/WS14 under WS06 policy | Submit evidence; cannot set own score |
| Token balance/ledger | Mother/WS15, if approved | Read projections; submit idempotent requests; never mutate balance locally |
| VPN entitlement/profile issuance | Mother authoritative entitlement service | Display status and use device-bound profile under OS permission |
| Personal local memory/preferences | User-controlled local store, WS03/WS06 policy | May operate offline; sync only by explicit contract |
| Local inference | Device within consent, WS02 budget and WS06 policy | Bounded safe operations; no network/economic authority |

Bridge transports authenticated versioned messages and sync metadata. It does not approve identity, token issuance, trust, task assignment or VPN entitlement.

### Identity separation

Keep separate entities and lifecycles for user/person identity, device/node identity, session/credential, wallet/ledger account (if approved), VPN entitlement/profile, and agent role/capability. Link them through explicit revocable relationships, scopes, retention and audit. Device identity uses a random installation ID and public-key-bound credential; hardware-derived fingerprinting is not used. Installation identity is not proof of a person's identity.

### Client roles

- Android: first end-user client; enrollment, chat/request UI, device status, approvals and gated token/VPN flows.
- Windows Desktop: later user workstation client and optional compute node; not an Android UI clone.
- Windows Agent: bounded headless/tray node runtime, not a full assistant client or privileged Console.
- iOS: later, after Android/Core contracts stabilize.
- Mother Console: separate privileged administration surface; never merge its authority into Desktop.

Parity means contract and security consistency, not identical UI features.

## 3. MVP decision and Local AI Runtime v0.1 reconciliation

### Recommended single user journey

An Android user enrolls a device, sees authoritative account/device status, submits a request to an authorized assistant path and receives a policy-checked response with auditable task/service status. If token/VPN commercial approvals are complete, this journey may include entitlement purchase/activation.

The longer sequence “welcome tokens → real payment → VPN provisioning → background node rewards → Kadrovik task rewards” is not automatically approved. Each step adds legal, payment, abuse, security and operational dependencies.

### Delivery gates

**Gate A — Core authority skeleton**
- User/device/session identity boundaries.
- Device enrollment, revocation and heartbeat.
- Versioned contracts and policy checks.
- Durable task request/attempt lifecycle.
- Append-only audit events and trace correlation.
- No real token value, paid VPN or reward issuance.

**Gate B — Android alpha**
- Thin Android client for enrollment, status and one request journey.
- Offline-safe deterministic shell.
- Optional local intent classifier/runtime adapter only if resource tests pass.
- Explicit external-model consent and routing policy.
- No background LLM inference.

**Gate C — Ledger and VPN entitlement prototype**
- Ledger with immutable postings, idempotency and accounting invariants.
- Entitlement as a separate domain object with device binding, quotas and expiry.
- Payment provider sandbox/webhook verification only until legal, provider and security gates are approved.
- No assumption that a “non-withdrawable token” is automatically outside financial, payment or consumer regulation.

**Gate D — Controlled internal node work**
- Trust events, task assignment, verification, quarantine and manual review.
- No passive token issuance merely for installation or heartbeat.
- No public distributed compute or broad microtask marketplace before anti-fraud validation.

**Gate E — Wider rollout**
- Production payments and VPN only after legal, privacy, security, incident-response, support and operational reviews.
- Windows Agent/desktop node after isolation and resource enforcement are proven.
- External Kadrovik/OSINT remains a separately reviewed product.

The Local AI Runtime v0.1 plan remains the WS02/Android capability specification and benchmark suite. It is not the sole product-level MVP. Runtime abstraction, resource governance, privacy controls and acceptance tests remain required if local inference is included.

## 4. Scope rule for the next 60–90 days

Adopt “one primary user journey” as a planning constraint, not an arbitrary calendar commitment. The proposed journey is Android ↔ Mother/Core. Duration must be estimated after staffing, minimum device, payment/VPN scope and hosting assumptions are approved.

Freeze implementation of iOS and cross-platform UI parity; voice/multimodal assistant; SMM, medical, legal, accounting and other specialist personas; mandatory external ChatGPT/API integration; full external Kadrovik/OSINT; broad B2B portal and game UI; public distributed compute and mass microtask rewards; expensive dedicated GPU purchases before measured demand.

Optional model providers remain adapters. No external provider is Core authority or a required dependency.

## 5. Contracts v1 as executable interface

JSON Schema/OpenAPI must become executable compatibility assets, not passive documentation. Target structure:
- contracts/v1/openapi.yaml for HTTP surfaces once HTTP is selected;
- contracts/v1/jsonschema/ for canonical event/request/response schemas;
- contracts/v1/tests/compatibility/ for positive, negative, replay, authorization and migration fixtures;
- generated Kotlin, Swift and C# SDKs only for supported client languages;
- generator version/configuration and schema-to-code drift checks.

Do not add empty generated directories or hand-maintained duplicate DTOs. Select generators and wire formats through ADRs. CI must validate schemas, generate clients deterministically, compile generated clients and run backward/forward compatibility tests. Breaking changes require a major contract version and migration window; additive optional fields must follow the declared compatibility policy.

## 6. Backup & Recovery as P0 foundation

Backup/recovery is a P0 architecture and data-integrity requirement, even if production backup for every domain is not delivered in the first Android alpha.

Required controls:
- Encryption at rest and authenticated integrity/signature.
- Versioned manifests/snapshots, source/domain/device identity and migration chain.
- User consent for personal-data backup/export, with clear scope and retention.
- Documented portable export formats where feasible.
- Isolated restore; verify hashes/signatures and domain invariants before activation.
- Append-only restore audit: actor, source snapshot, target, result and timestamp.
- Tested key recovery/wrapping; no plaintext long-term secrets in backups.

Long-lived private keys should normally be regenerated/re-enrolled, not copied into backups. Session tokens must be revoked/reissued. VPN credentials/configuration require separate secret handling and device binding; never include reusable private keys in plaintext. If encrypted backup of a recoverable secret is required, use separately protected versioned key wrapping and explicit consent.

Ledger restore must verify balanced postings, unique idempotency keys, immutable event continuity and rebuilt projections. Restoring a balance number without authoritative postings is unacceptable.

## 7. Core execution and audit controls

### Tool execution

The model proposes a typed tool request; it neither executes nor authorizes it. Execution requires:
1. Allow-listed tool and version.
2. Authenticated principal, device and agent role.
3. Exact resource/action scope.
4. Policy decision at execution time.
5. Rate and resource budgets.
6. Approval for high-impact operations.
7. Dry-run where meaningful.
8. Sandboxed execution and bounded filesystem/network access.
9. Idempotency key and trace ID.
10. Result validation, reviewer decision and audit record.

No arbitrary shell/code execution on a user's device or Mother host. Record compensating actions only where a real rollback exists; do not promise universal rollback.

### Independent reviewer

Reviewer is not merely a second prompt. It is an independently enforced policy/validation stage with deterministic checks for schema, authorization, allowed source classes, PII egress, budget, tool scope and prohibited actions. Model-based quality review may supplement but cannot replace these checks or authorize side effects.

### Trace and audit

Define a versioned event envelope with trace ID, actor/user reference, device/node reference, role/capability, task/attempt IDs, tool identifier/version, input/output hashes (not raw content), policy decision/reason, model/runtime version where applicable, token-accounting reference (not mutable balance), latency, reviewer result and timestamp.

Sensitive identifiers must be scoped/pseudonymized under the privacy telemetry policy. General logs must never contain prompts, responses, secrets or full tool payloads. Audit retention and access require explicit policy.

## 8. Kadrovik separation

**Kadrovik.Internal (WS14):** device/node trust signals, assignment eligibility, task routing, honeypot/cross-validation, fraud signals, quarantine recommendation, reward eligibility evidence and audit. It does not own global task lifecycle (WS04), identity authority (WS06) or direct ledger mutation (WS15).

**Kadrovik.External (WS13):** separate product boundary for OSINT/candidate/company reports and B2B API. It has separate legal basis, terms, access control, data retention, source policy, user-rights workflow, abuse review and accountability.

Public availability of a source does not by itself make every processing purpose lawful. External checks must use authorized open sources only, prohibit credential bypass/private data acquisition and harassment/discrimination use cases, record source/date/provenance and confidence, disclose limitations and support correction/deletion where applicable. Reports are not legal findings or automated determinations of guilt. Do not share external-person data with Internal trust scoring or device profiling by default.

## 9. Token ledger and VPN boundaries

The proposed closed, non-withdrawable loyalty-unit positioning is a product/legal hypothesis, not a legal conclusion. Classification depends on actual functionality, marketing, redemption, transferability, payment flows, counterparties and jurisdiction. Obtain qualified review before sale, issuance, transfer, expiry, freeze, penalty or burn rules are implemented.

If approved, ledger rules:
- Append-only postings; balance is a derived projection.
- Explicit operation types: purchase, verified task reward, VPN spend, AI/service spend, referral, adjustment, expiry and burn, each with controlled authorization.
- Idempotency, double-entry or equivalent conservation invariants, reversal entries rather than destructive edits.
- No direct balance mutation by clients, agents, models or Kadrovik.
- Freeze/quarantine is separate from forfeiture; disputed funds are not silently burned.
- Issuance caps and anti-fraud rules require evidence and fairness review.
- Every reward links to a verified task/trust event; no reward solely for install or heartbeat.

VPN entitlement is a separate server-authoritative object with limits such as duration, traffic, device count, region, priority and optional static-IP capability. Profile issuance/revocation, private-key custody, expiry and abuse response require dedicated security design. A token balance must not itself grant network access.

Payment webhooks require signature verification, replay protection, idempotency, reconciliation and provider transaction references. No production card/QR/crypto payment method is approved by this audit.

## 10. Intelligence Center maturity

Stage capabilities:
1. **Model Router:** route task classes among local, Mother-hosted and optional external providers; enforce consent, residency and data classification before dispatch.
2. **Evaluation Harness:** Russian-language, code, structured output, safety, latency, memory and resource test sets.
3. **Knowledge Base:** versioned, provenance-aware retrieval over approved documents/code/data.
4. **Learning Loop:** only after safety, consent, evaluation and rollback controls exist; no training on user data by default.

External providers remain optional adapters. Local-only and approved-residency modes must be enforceable. External dispatch requires explicit policy/consent, PII minimization, destination logging and user-visible indication. OSINT-person workflows do not use external models by default without a separate lawful, privacy-reviewed policy.

## 11. Android local model and resource policy

At the time of this audit, Qwen2.5 0.5B/1.5B/3B GGUF Q4_K_M were benchmark candidates. ADR-0001 later selected Qwen2.5-1.5B GGUF Q4_K_M with llama.cpp for the v0.1 Android baseline. The 0.5B/3B tiers remain unselected alternatives. Verify exact model revisions, tokenizer, context behavior, quality, ABI, device performance and distribution rights in MODEL_LICENSE_LEDGER.md.

Android must distinguish chat UI, local inference lifecycle and VPN/network service lifecycle so failure in one does not unnecessarily terminate the others. Exact process/service arrangement must respect Android foreground-service and background-execution rules and requires a platform ADR.

Resource policy inputs include battery, thermal status, available memory, foreground/background, charging and network type. Battery thresholds such as 25% are tuning candidates, not universal policy. Critical thermal state must stop/defer local inference. Background execution must not run free-form LLM generation; allow only bounded OS-compliant heartbeat/sync work. Low memory may unload inference or route to server only if the user permits that data flow. Never silently upload prompts as fallback.

## 12. Estimate and schedule realism

The existing 36–59 person-day estimate covers the local runtime vertical slice only. It does not cover Android + Mother + identity + tasks + ledger + VPN end-to-end.

Produce a separate estimate after the remaining audit files are received and the owner confirms the P0 journey. Split architecture/contracts; Mother identity/device/task/audit skeleton; Android enrollment/status/request client; optional local inference; ledger prototype/invariant tests; VPN entitlement/profile lifecycle; payment sandbox/legal/security gates; internal anti-fraud; end-to-end tests, backup/restore and operations.

Do not claim a 90-day delivery date from the submitted outline alone. Include person-days, staffing assumptions, external dependencies, critical path, risk reserve and exclusions. Production payments, VPN operations, public token issuance and 50–200-user beta require separate readiness gates.

## 13. Accepted, modified and rejected proposals

| Proposal | Treatment | Reason |
|---|---|---|
| Core/Bridge/clients separation | Accept, clarify authority domains | Matches boundaries; personal local data is not automatically server-owned |
| Clients are not authority for network/economic decisions | Accept | Core owns identity, trust, tasks, ledger and entitlements |
| Generate SDKs and compatibility tests | Accept as target; generator via ADR | Avoid premature tool selection and generated-code drift |
| Backup/recovery is P0 | Accept | Domain delivery and recovery-key design still required |
| Separate user/device/session/wallet/VPN/agent role | Accept | Independent lifecycle and authorization |
| One Android-led journey for 60–90 days | Accept as planning rule; duration unapproved | Staffing and dependency estimate required |
| Freeze iOS/voice/specialist UI/external OSINT | Accept as implementation freeze proposal | Preserve architecture placeholders; do not delete |
| Local/server/optional external model routing | Accept as hypothesis, not model choice | Requires license, quality, residency and hardware evidence |
| Kadrovik.Internal and External split | Accept | WS14 and WS13 align; add privacy/legal firewall |
| Public source list automatically safe | Reject as blanket assumption | Public availability does not eliminate purpose/privacy obligations |
| Reviewer as independent model | Modify | Deterministic policy validation must be independent of prompts |
| Trace with raw input/output | Reject raw-content logging | Use hashes/metadata under privacy telemetry T0–T4 |
| Exact Qwen model sizes/quantization | Benchmark candidates only | Artifact/license/device evidence not yet approved |
| Battery below 25% disables all inference | Provisional candidate only | Tune by device, workload and user policy |
| 50 welcome tokens/passive daily rewards | Not approved | Economic, legal and Sybil/anti-fraud analysis required |
| Tokens are legally not crypto/payment/security | Not accepted as legal conclusion | Depends on actual function and jurisdiction |
| Production payments/VPN in first MVP | Conditional | Requires provider, legal, security, operations and support gates |
| 90-day plan / 50–200-user beta | Not a commitment | No staffing, schedule or readiness evidence |
| Buy dedicated multi-GPU server | Defer | Validate workload cheaply first; purchase only from measured utilization/TCO |

## 14. Definition of Done for the first vertical slice

The owner-approved release candidate must demonstrate:
- Android enrollment and revocation with server-authoritative device status.
- Authenticated Core request path and explicit offline behavior.
- Task lifecycle with idempotency and unknown-outcome reconciliation.
- Tool allowlist, execution-time policy and sandbox boundaries.
- Trace/audit coverage without content/secret leakage.
- Optional local model can be disabled/unloaded without breaking the core app.
- No external-model egress in local-only mode.
- Backup/restore fixture for included durable data and no plaintext long-term secrets.
- If ledger is included: invariant, replay, race, reversal and projection-rebuild tests.
- If VPN is included: entitlement expiry/revocation, device binding, key lifecycle and network-failure tests.
- Reproducible test artifacts on named hardware/builds.

Merging this document or passing architecture checks does not mean runtime capabilities are implemented.


## 15. Owner-confirmed five-plane architecture

The project-level architecture is organized into five logical planes:

1. **GLAFIRA Core — brain and policies.** Orchestration, identity/policy authority, durable task decisions, authorization and audit.
2. **Bridge — secure exchange between devices and server.** Pairing, authenticated transport, synchronization and message delivery. Bridge does not make Core policy decisions.
3. **Android/Desktop/iOS — thin clients.** User interaction, local permissions, status, approvals and bounded local operations. Android is first; Desktop has a distinct workstation/node role; iOS is deferred until the first path is stable.
4. **Intelligence Center — models, knowledge and quality evaluation.** Model routing, local/server/optional external runtime adapters, approved knowledge retrieval and evaluation harness. It provides capabilities; it does not authorize side effects.
5. **Commercial Network — tokens, VPN, billing and B2B.** A separate commercial domain with ledger, entitlement, payment and B2B interfaces, subject to independent legal, security and operational gates.

These are logical architecture planes, not five mandatory deployable services. Start with a modular Core and explicit interfaces; extract processes only when isolation, scaling or deployment evidence justifies it. Bridge is a boundary/subsystem, Intelligence Center is a capability plane, and Commercial Network is a domain plane. Mother Console remains a separate privileged administration app and is not a sixth client role or part of Desktop.

This five-plane view complements the five product groups in PRODUCT_TOPOLOGY.md; it does not replace their runtime identity and release boundaries. The Android-led vertical slice should cross only the minimum required interfaces and must not implement the entire Commercial Network or Intelligence Center in advance.


## Follow-up owner clarification: current integration-test deployment (2026-12-04)

This audit's broader Android ↔ Mother/Core vertical-slice recommendation is not the current two-app test topology. The owner has specified GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop, each with its own local core/runtime and SQLite, communicating through Bridge (REST + WebSocket). No third separately deployed GLAFIRA Server application is part of this test setup. Android remains locally operational while the laptop is off. For shared synchronized records Mother Desktop wins conflicts regardless of timestamps; Android-only data remains local. Queue, journal and reconnect behavior are in [ADR-0005](adr/0005-android-mother-desktop-sync-policy.md).

The server-authority tables and future network vertical-slice recommendations above remain applicable only to a separately approved future server/network deployment. They must not override the current two-app test decision or imply that the current Mother Desktop is merely a thin client for a server process. This clarification does not claim the Bridge or either local core is already implemented.
> **Superseded for Stage 1 by the owner decision dated 2026-12-05:** The clarification immediately above records the historical 2026-12-04 Android + Mother Desktop local test proposal. Stage 1 is now GLAFIRA Android and GLAFIRA Server Desktop as authenticated clients of one server-hosted Mother Core. The two-local-Core topology, laptop-offline authority, Mother Desktop conflict preference and “server future” statements above remain audit history only and are not implementation authorization. Follow ADR-0006/ADR-0007 and the canonical P0.1 baseline.
