# ADR-0006 — Consolidated owner decisions 1–54 and v1.0 scope boundary


## Owner-approved Stage 1 delivery and test sequence — 2026-12-05

This clarification supersedes conflicting topology and delivery statements in this ADR:

1. Stage 1 delivers exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Windows Server**.
2. The Windows Server application is the selected Windows build for the first stage. Its installation hosts and operates the authoritative GLAFIRA Mother Core and, as implementation proceeds, the three owner-selected models, persistent storage, bot containers and isolated workspaces on the Windows computer selected as the server node.
3. The first installed-device integration mode connects Android to the Windows Server application over the owner's **local network without Internet access**. The Windows Server computer is the authoritative endpoint; Android does not run a second authoritative Core.
4. Internet connectivity is a later implementation and test stage. It extends the connection mode without changing the final product architecture or replacing the local-network acceptance stage.
5. Ordinary **GLAFIRA Windows Desktop** is derived later from the shared Windows Server codebase by excluding server-hosting and administration modules. It is not a separate Stage 1 deliverable.
6. The final architecture and planned functionality are unchanged. The stages define implementation, installation and real-device verification order, not a reduced product scope.

The Windows Server application is both a user-facing application and the Windows host/manager for the authoritative server runtime. This does not require a separate third user-facing application or a separate cloud host for the initial LAN test. This decision does not claim that the runtime, API, models, storage, containers or network modes are already implemented.

- **Status:** Accepted by project owner
- **Date:** 2026-12-05
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Open Source
- **Supersedes/refines:** conflicting local-core, separate-server-host and client-only Server Desktop statements in earlier proposals.
 
## Purpose and authority

This ADR consolidates the owner's answers to the 54-question architecture review. The selected option is normative; compatible details from the second answer are included. Decision 7 is the owner's direct clarification, not either proposed option.

These decisions define scope and expected behavior. They do **not** prove that a feature, runtime, integration, test or production service has been implemented. Implementation status remains governed by the Implementation Register and executable evidence.

## I. Architecture and products

### 1. Delivery sequence and RRS freeze

The delivery order is: (1) implement and package GLAFIRA Windows Server and GLAFIRA Android; (2) install both on real Windows/Android devices and verify the complete connection and user flows over a local network with Internet access disabled; (3) stabilize the applications and server runtime against real-device results; (4) add and verify Internet connectivity as a later network stage; (5) derive ordinary GLAFIRA Windows Desktop from the shared Server codebase; (6) proceed to later architecture stages under their existing scope gates. RRS/federation remains frozen until v1.0 and explicit scope reopening.

**RRS is out of active scope until v1.0.** WS13–WS16 and supporting research/specifications are moved to `docs/experimental/rrs/` or retained there as frozen reference material, with status **Frozen until v1.0**. They are not active roadmap items, implementation assignments or acceptance criteria. The README and scope-freeze register state: **“RRS is out of scope until v1.0.”** No RRS planning or implementation is scheduled before the first-stage acceptance gate.

### 2. Desktop technology and update security

Tauri 2 + Rust is accepted for **GLAFIRA Mother Desktop** and future **GLAFIRA Desktop Node**. Use the official Tauri updater plugin and signed artifacts: Ed25519 signatures; private signing key only in protected GitHub Actions Secrets (for example `TAURI_SIGNING_PRIVATE_KEY`); public verification key in trusted updater bootstrap configuration, including `tauri.conf.json`; GitHub Releases as initial channel; publish the signed manifest only after every referenced artifact is uploaded and verified. Define signed rollback/recovery; unsigned downgrade is prohibited. Use capability-based permissions and narrowly scoped Rust commands; no broad shell/arbitrary host commands for Desktop Node. Remote connections require HTTPS/TLS, authentication, scoped authorization, replay protection and credential rotation. Dangerous Mother actions require policy checks and audit. Individual frontend libraries/plugins/versions still need review.

### 3. Mother network modes

Stage 1 connection rollout is staged: first, Android connects to the Windows Server host over the owner's trusted local network with Internet access disabled; later, an explicitly enabled Internet connection mode is implemented and tested. Both modes connect to the same authoritative Mother Core and enforce distinct network boundaries, authentication and firewall rules. Distributed/federated networking remains out of scope until v1.0. No hidden or silently enabled remote mode.

### 4. Multi-computer synchronization and data authority

Use entity-specific synchronization:
- Owner-controlled user data, personal memory, settings and project context use the versioned Operation Log + tombstones for the Stage 1/MVP replication protocol, with explicit domain-specific merge rules. CRDT is deferred for later evaluation only where a concrete collaborative-editing need and validated implementation exist (owner-approved refinement in ADR-0007, 2026-12-04).
- Token ledger, VPN entitlement, device trust, audit events, identity, credentials, permissions, task lifecycle and other security-critical state are not generic CRDT/LWW data. They are controlled by the authoritative Core/domain service when deployed and use authorized append-only/idempotent transitions.
- Economic/security event histories use append-only records, idempotent event IDs and auditable compensating events where correction is required. Balances/views are projections, not mutable source-of-truth records.
- CRDT does not bypass authorization or domain invariants; last-write-wins is not a universal fallback.

For the Stage 1 Android + Windows Server test pair, the Windows Server host runs the one authoritative Mother Core and Android connects to it over the LAN. The LAN test must work with Internet access disabled. Offline Android behavior may preserve permitted local drafts/cache/outbox records but must not create a second authoritative Core. The operation log must preserve valid concurrent operations; a sender removes an outbox event only after durable per-event ACK; see ADR-0007. Security/economic domains remain outside generic client-side CRDT reconciliation. Internet transport is added in a later implementation stage.

### 5. Mother as a future RRS node

Mother may become an RRS node later, but not in v1.0 active scope. First it must pass acceptance as the stable local owner control center for devices, models, tasks, backup and privacy. Any later node role requires a separate experimental feature flag and explicit owner enablement.

## II. Core, memory and task management

### 6. MVP memory structure and storage

For v0.1 use three memory levels only: short-term dialogue history; long-term owner facts; project memory for the current task/context. Knowledge base, archive and separate agent memory are post-MVP. Use SQLite for explicitly client-local persistence and PostgreSQL for the authoritative Mother Core hosted by the Stage 1 Windows Server application. Prefer a maintained option such as `sqlite-vec` where vector retrieval is justified. Do not introduce a separate vector DB for v0.1. Do not select `sqlite-vss` as the new default; if already used, record a migration plan.

### 7. Long-term memory capture

GLAFIRA autonomously identifies useful owner facts for long-term memory. It must not interrupt the owner with a confirmation question for every fact or impose a fixed first-100-confirmations workflow. The owner can review, edit and delete stored facts through memory controls. Credentials, passwords, API keys and other secrets belong in secure credential storage, not ordinary long-term memory.

### 8. Memory contradiction audit

Contradiction checking is a separate scheduled background workflow, not part of synchronous chat/request handling. It is not implemented in MVP. A later workflow may run periodically (for example daily) and must not block chat or increase user-operation latency.

### 9. Reviewer outcomes in MVP

MVP reviewer protocol implements only **ACCEPT** and **REJECT**. High-risk work may use a simple **HUMAN_HOLD** requiring owner approval. Full REVISE and ESCALATE orchestration is deferred until a reliable task state machine, audit trail and execution budgets exist.

### 10. Reviewer independence and quality gates

Reviewer must be independent from executor: separate model and context, distinct system instructions, no self-approval. Initial coding-review pair: Qwen2.5-Coder 14B and Qwen2.5-Coder 7B (executor/reviewer assignment may be reversed by resource availability). Deterministic tests, linters, contract checks and security scans are the primary truth. LLM review is advisory, never a replacement for deterministic gates.

### 11. Task reassignment

MVP first establishes reliable execution by one assigned agent with durable queue, task states, timeouts and retries. Dynamic reassignment is later, after telemetry, budgets and failure taxonomy exist.

### 12. Roles and agent creation

MVP roles are fixed: **coder, tester and reviewer**. Orchestrator is an internal system module, not a user-created role. GLAFIRA may not create/activate roles or agents autonomously. New roles require explicit owner approval, review, permissions, budgets and audit policy.

## III. Security and personal data

### 13. Password manager

A general-purpose password manager is not MVP. Store GLAFIRA device tokens, API keys and session secrets using platform secure storage: Android Keystore, Windows Credential Manager/DPAPI, macOS Keychain and Linux Secret Service/libsecret or KDE Wallet as appropriate. Do not turn GLAFIRA into a user password vault in this phase.

### 14. Vault ownership boundary

If a separate password vault is approved later, access is owner-only until a separately reviewed corporate product exists. No shared/team/family access or administrator override is implied.

### 15. Android-to-Mother data transfer

In MVP Android may send dialogue text and minimal client-health/state metrics required for operation. Contacts, photos, calendar, location, SMS, call logs and browser history are denied by default. Any later data category requires its own explicit consent, revocation path, local preprocessing and redaction before synchronization.

### 16. Privacy control center

MVP includes a privacy view showing data stored locally, data synchronized between devices, data sent to external providers and what can be exported/deleted. Provide export, delete, revoke-device and pause-sync controls. Distinguish local data, synchronized data and external-provider egress.

### 17. Recovery

Recovery uses a recovery key or owner-created backup of the encryption key. No secret questions, email/phone support bypass or service-side encryption reset. Loss of all recovery material means loss of access to encrypted data. Provide a restore wizard that validates the recovery key and backup integrity and explains safe offline storage.

## IV. AI and models

### 18. AI Scout

AI Scout is not MVP. Consider it only after the base model router and evaluation harness are stable.

### 19. Model onboarding

A future AI Scout may recommend models but may not connect, download, enable or add a model to runtime autonomously. Each model requires owner approval, license check, security review, benchmark, size/latency review and explicit allowlisting.

### 20. Quota and usage dispatcher

MVP uses simple accounting: model tokens, errors, latency, fallback events and budget per task/user/device. Redis is transient/hot state; SQLite locally and PostgreSQL on server Core retain durable history. Do not build a complex multi-provider quota platform while the initial provider set is limited to local Ollama/models.

### 21. Fallback behavior

Automatic fallback is allowed only among pre-approved models/runtimes. Never download or select arbitrary internet models automatically. Log fallback and show the user when capability/quality is materially degraded.

### 22. Durable task execution

Every durable task needs a state machine, checkpoint, idempotency key, timeout, retry count and safe resume after process restart. Use SQLite for explicitly client-local state and PostgreSQL for the authoritative Mother Core hosted by the Stage 1 Windows Server application. Redis alone is not durable task storage.

### 23. External providers

In MVP every external-provider action requires separate explicit owner approval. Before egress enforce consent, data classification, PII masking, budget caps, host allowlist and audit logging. Secrets and personal data must not be sent without explicit permission. Persistent standing provider policies are deferred.

## V. Voice assistant

### 24. Voice scope

Voice control is not MVP. MVP interaction is text-first.

### 25. Wake phrase

Always-on wake phrase is not MVP. If voice is later introduced, begin with explicit push-to-talk.

### 26. Speech recognition

If voice is introduced, speech recognition is local by default (Vosk, sherpa-onnx or reviewed equivalent). Cloud STT is disabled by default and requires separate explicit consent and privacy disclosure.

### 27. Voice scenarios

First voice milestone, if approved, is basic push-to-talk transcription. Complex voice actions follow only after the basic pipeline is reliable.

### 28. Background voice

Background voice is prohibited in MVP. A later opt-in mode requires persistent visible microphone indicator, one-tap stop/disable and no recording retention by default.

## VI. RRS and distributed compute — frozen until v1.0

### 29. RRS boundary

RRS is a separate future layer, not part of GLAFIRA v1.0 active scope. It remains frozen until Android + Mother first-stage acceptance and explicit v1.0 scope reopening.

### 30. Eligible nodes

If RRS is later approved, initial participation is limited to owner devices and explicitly trusted participants. Third-party/public servers and commercial proxy infrastructure require a separate product and legal model.

### 31. Resource consent

Every resource category requires separate opt-in and revocation: network, CPU, GPU, storage, VPN exit and microtasks. Provide a visible kill switch.

### 32. Resource governor

Future nodes must support schedules and hard limits for CPU, GPU, RAM, temperature, battery, traffic, network and user priority. Device safety and foreground user activity take precedence.

### 33. Automatic task discovery

Automatic search for RRS work is off by default. It may run only after explicit owner authorization. The operator must see task category, reward, required resources and privacy class before participation.

### 34. Node identity

Future enrollment uses Ed25519 device keys, Mother enrollment, QR/code pairing, key rotation and revocation. Maintain a device record/certificate chain and revocation state. Do not invent custom cryptography; any device fingerprint must be privacy-reviewed and must not silently become an invasive hardware fingerprint.

### 35. Trust Score and appeals

Trust Score must be transparent, evidence-based and contestable. Expose criteria/event history; use temporary quarantine and human review where appropriate. No permanent ban without an appeal path.

### 36. Task visibility

Node operators see task category, resource requirements, reward, privacy class, deadline, status and anonymized result. Sensitive payloads/private user data are not exposed.

## VII. Token and RRS economy — frozen

### 37. Token classification and positioning

Token is an internal GLAFIRA service/loyalty accounting unit, not a cryptocurrency, security, investment asset or external payment instrument. It is not redeemable into fiat or transferable outside the service. Any materially different future design is a separate legal/product decision; jurisdiction-specific legal review remains required.

### 38. Token implementation gate

Do not implement Token, token ledger, placeholder balance or economic circulation in MVP. Begin implementation only after distributed compute is operational and work verification is demonstrably functioning. RRS remains frozen until v1.0.

### 39. Reward verification

When Token is eventually implemented, rewards may be issued only for useful work independently verified and accepted. Unprocessed, unverified or suspicious work earns no reward. Anti-fraud and cross-validation precede issuance.

### 40. Reward model

When the future economy is approved, begin with one simple reward model. Differentiated tariffs for mobile, desktop, VPS, GPU, bandwidth or region are later work and require telemetry.

### 41. AI request cost accounting

MVP may record model token usage, errors, fallback events, latency and budget consumption. Complex pricing for VPN, Premium speed, OSINT, image generation and B2B SLA is deferred. Usage accounting does not authorize Token or paid settlement.

## VIII. Backup, recovery and synchronization

### 42. Backup providers and encryption

Google Drive and Yandex Disk are approved candidate destinations with provider-agnostic architecture. All backup payloads must be encrypted client-side before upload; encryption keys must not be stored in the same cloud account/location. Require explicit consent, minimal metadata and deletion support.

### 43. Multiple backup locations

Support at least local backup plus one cloud destination in the first backup milestone. Design for later 3-2-1 coverage and S3-compatible, WebDAV, NAS and encrypted USB targets. A single copy is not sufficient recovery protection.

### 44. Backup integrity

Use checksums, signed manifests and versioned snapshots. Periodically perform test restore. UI distinguishes backup created, integrity verified and restore test passed/failed.

### 45. Restore wizard

Provide guided restore: select backup, enter recovery key, verify integrity, restore supported data and show completion/error report. Restore balances, VPN entitlements or device records only when those domains are implemented and their authoritative records are present; never invent authoritative values.

## IX. Platforms and acceptance

### 46. iOS

If/when iOS is reopened, use Kotlin Multiplatform for shared domain logic with native SwiftUI UI. iOS is frozen until Android/Core are stable and accepted; it is not an MVP deliverable.

### 47. Platform feature parity

Android and Mother do not have identical feature sets. Android is a lightweight user-facing client for chat, supported account/service views, heartbeat and bounded light tasks. Mother is the owner control center for models, devices, tasks, backup, metrics, bots, logs and authorized administration. Contracts must be consistent, features platform-appropriate. Android keeps only explicitly designated client-local state and SQLite where needed; the Windows Server installation hosts the one authoritative Mother Core for the current test topology.

### 48. Android + Mother acceptance suite

Acceptance covers installation/registration, Android-to-Windows-Server connection over a LAN with Internet disabled, offline drafts/queue, Windows Server shutdown/restart, reconnect, idempotent synchronization and no data loss. Where corresponding services are actually enabled, verify authoritative behavior. Include battery/thermal guards, crash/ANR checks and partial automation in CI/device lab. The Windows Server application is the Windows host; do not add a separate third server for the first LAN test.

### 49. Minimum Android device

Realme 8i (RMX3151, 4 GB RAM, Android 13) remains the minimum reference device, or an objectively equivalent low-end device. Establish performance, memory, battery and thermal budgets. Disable local LLM or degrade to server-only/intent fallback when device limits are exceeded.

## X. Products, roles and commercial boundaries

### 50. Internal Kadrovik

When later reopened, Internal Kadrovik manages agents and nodes: enrollment, capabilities, trust evidence, task routing, honeypot, quarantine, verification and audit. It does not manage real-world organization HR, recruitment, hiring/firing or employee KPIs. WS14 remains frozen until v1.0.

### 51. Initial roles

The first version uses coder, tester and reviewer only. A system orchestrator may exist internally but is not a user-facing specialist role. Lawyer, doctor, accountant, SMM, commercial director and medical/scientific consultant roles are later products/features, not MVP roles.

### 52. Standard and Premium

If Standard/Premium tiers are enabled, MVP differentiation is limited to quotas/limits, queue priority, supported devices and possibly service speed. Different model families by tier are deferred until base system and quality gates are stable.

### 53. Banking and sole-proprietor finance

Banking, payment custody and business-finance functionality are outside GLAFIRA and require a separate product/repository and separately reviewed legal structure. Do not infer a finance application from a banker role or accounting data.

### 54. External Kadrovik / OSINT

External OSINT Kadrovik is a separate product, not a default GLAFIRA feature. It requires legal/privacy review, source allowlist, lawful-purpose controls, audit, retention/deletion rules, user agreement and anti-stalking/misuse protections. The main repository may retain only an experimental integration point. WS13 and WS16 remain frozen until v1.0 and separate approval.

## Acceptance and change control

- Decisions 1–54 are the owner's accepted architecture/scope baseline as of 2026-12-04.
- A later change requires a new owner-approved ADR that explicitly identifies the superseded decision.
- RRS/WS13–WS16 remain frozen until v1.0; archived material is not implementation authorization.
- No statement in this ADR certifies code, runtime, provider, workflow, backup or acceptance tests as implemented.
