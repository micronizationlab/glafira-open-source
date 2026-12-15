> **Current owner-approved architecture (2026-12-15):** The server-hosted Mother Core is the sole shared-data and identity authority; GLAFIRA Android and GLAFIRA Server Desktop are authenticated clients. The former Windows Core Lite + SQLite shared-authority topology in older ADR-0010/0016/0020 wording is superseded; Core Lite may exist only as a non-authoritative development/test harness. “Stage 1” and “Stage 2” are architecture/deployment labels, not project phases, delivery order, priority gates or a reason to defer work. The whole project is evaluated and advanced in parallel within the owner's explicit authorization boundaries. This clarification does not claim implementation.


# ADR-0006 — Consolidated owner decisions 1–54 and v1.0 scope boundary


## Owner-approved Stage 1 topology supersession — 2026-12-05

This owner clarification supersedes conflicting topology and deployment statements in this ADR, including the earlier two-local-core test configuration and the assumption that Server is merely a future deployment profile:

1. Stage 1 contains exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**.
2. The **GLAFIRA Mother main Core runs on the server**, alongside the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces.
3. **GLAFIRA Server Desktop** includes all ordinary GLAFIRA Desktop user functionality plus expanded server-administration interfaces and modules. It is not merely a mode switch or a server-only dashboard.
4. Ordinary **GLAFIRA Desktop** is a later product/build profile derived from the same modular codebase by excluding server-administration modules. It is not a separate Stage 1 deliverable.
5. Android and Server Desktop are clients of the server-hosted Mother and must use explicit authenticated service boundaries. Do not assume a local Mother Core sidecar or independent local authoritative Core in either client.
6. Server infrastructure is not a third user-facing application. It is the execution environment for Mother, models, storage, containers and workspaces.

All earlier statements in this ADR that describe Mother Desktop as hosting the main Core, local and server profiles as equivalent Stage 1 execution topologies, or a separately deployed Server as merely future optional infrastructure are historical and superseded where they conflict. This supersession also governs conflicting local-Core, local-authority and Mother-Desktop-journal statements elsewhere in the repository, including the README, scope freeze, implementation register, product topology, ADR-0005/0008 and legacy Android/Bridge synchronization specifications. Conflicting local-Core and local-authority wording in other documents is historical and is not implementation authority. The accepted server-authoritative topology is this section together with ADR-0007 and PRODUCT_SCOPE_FREEZE.md. Synchronization, security and recovery constraints remain applicable where compatible with this single-authority model. Other decisions remain applicable only where compatible with this topology and the later server-authoritative security and synchronization design. This ADR update does not claim any runtime component is implemented.

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Open Source only
- **Supersedes/refines:** conflicting candidate-only scope, synchronization, platform and workstream statements in earlier proposals; the 2026-12-05 server-hosted topology in this ADR/ADR-0007 and the P0.1 canonical baseline supersede ADR-0005's historical two-local-Core test profile.

## Purpose and authority

This ADR consolidates the owner's answers to the 54-question architecture review. The selected option is normative; compatible details from the second answer are included. Decision 7 is the owner's direct clarification, not either proposed option.

These decisions define scope and expected behavior. They do **not** prove that a feature, runtime, integration, test or production service has been implemented. Implementation status remains governed by the Implementation Register and executable evidence.

## I. Architecture and products

### 1. Architecture labels and whole-project scope

The Stage 1 and Stage 2 labels classify architecture/deployment profiles only; they do not define chronological project stages, delivery order, priority or deferred work. The current shared-authority topology is server-hosted Mother Core with authenticated Android and Server Desktop clients. Server runtime, storage, worker isolation, backup, administration and client capabilities are parts of the same project scope and are evaluated in parallel under their respective owner-approved boundaries. RRS/federation and distributed compute remain separately frozen/out of active scope until the owner explicitly reopens that scope; this is a scope boundary, not a project phase.

**RRS is out of active scope until v1.0.** WS13–WS16 and supporting research/specifications are moved to `docs/experimental/rrs/` or retained there as frozen reference material, with status **Frozen until v1.0**. They are not active roadmap items, implementation assignments or acceptance criteria. The README and scope-freeze register state: **“RRS is out of scope until v1.0.”** No RRS planning or implementation is authorized while the explicit frozen-scope boundary remains in force.

### 2. Desktop technology and update security

Tauri 2 + Rust is accepted for **GLAFIRA Server Desktop**; ordinary GLAFIRA Desktop is a later profile/build of the shared modular desktop codebase. Any future Desktop Node requires a separate reopening decision. Use the official Tauri updater plugin and signed artifacts: Ed25519 signatures; private signing key only in protected GitHub Actions Secrets (for example `TAURI_SIGNING_PRIVATE_KEY`); public verification key in trusted updater bootstrap configuration, including `tauri.conf.json`; GitHub Releases as initial channel; publish the signed manifest only after every referenced artifact is uploaded and verified. Define signed rollback/recovery; unsigned downgrade is prohibited. Use capability-based permissions and narrowly scoped Rust commands; no broad shell/arbitrary host commands for Desktop Node. Remote connections require HTTPS/TLS, authentication, scoped authorization, replay protection and credential rotation. Dangerous Mother actions require policy checks and audit. Individual frontend libraries/plugins/versions still need review.

### 3. Mother server and client connectivity

Stage 1 Mother Core is hosted on the owner's **own computer**, which is the initial physical server node. A rented VPS, paid GPU service or public-cloud host is not required or selected. The computer may also run the Server Desktop client, but the server runtime and desktop client remain separate processes and security identities. The server's exact OS, CPU/GPU/RAM/storage and process supervisor remain subject to inventory and reproducible capacity tests; do not infer an OS or hardware profile.

Android and Server Desktop are authenticated clients of the owner-operated server through the Bridge/API boundary. The Bridge is a distinct logical transport/synchronization layer inside the FastAPI modular-monolith deployment for Stage 1, not a separately required microservice. Public-internet exposure remains disabled by default; local-network access is the initial connection path, and remote access requires the explicit ADR-0008 opt-in/security checklist.

### 4. Multi-computer synchronization and data authority

Use entity-specific synchronization:
- Owner-controlled user data, personal memory, settings and project context use the versioned Operation Log + tombstones for the Stage 1/MVP replication protocol, with explicit domain-specific merge rules. CRDT is deferred for later evaluation only where a concrete collaborative-editing need and validated implementation exist (owner-approved refinement in ADR-0007, 2026-12-04).
- Token ledger, VPN entitlement, device trust, audit events, identity, credentials, permissions, task lifecycle and other security-critical state are not generic CRDT/LWW data. They are controlled by the authoritative Core/domain service when deployed and use authorized append-only/idempotent transitions.
- Economic/security event histories use append-only records, idempotent event IDs and auditable compensating events where correction is required. Balances/views are projections, not mutable source-of-truth records.
- CRDT does not bypass authorization or domain invariants; last-write-wins is not a universal fallback.

In the current server-authoritative architecture, Android and Server Desktop are authenticated clients of server Mother. Client outboxes/drafts/cache are non-authoritative; the server validates and commits accepted operations. The former Mother Desktop journal location, local-Core authority and laptop-offline rules in ADR-0005 are superseded. Preserve the owner-approved 1 MiB configurable outbox limit and queue-full behavior for the Android client only; no equivalent Server Desktop limit is approved. Map the 90-day full synchronization-journal retention (without archive) to server-owned journal storage unless separately revised. Operation Log + tombstones and durable per-event ACK after receiver commit remain the protocol direction for applicable data, subject to server-authoritative entity-specific merge rules. Tombstones or equivalent anti-resurrection state must remain until all relevant client cursors have advanced; clients older than the retained cursor floor must be rejected from incremental replay and required to perform a full resynchronization. Security/economic domains remain outside generic client-side CRDT reconciliation.

### 5. Mother as a future RRS node

Mother may become an RRS node later, but not in v1.0 active scope. First the Stage 1 system must pass acceptance with the server-hosted Mother Core, authenticated Android and Server Desktop clients, server-side policy/task authority, backup and privacy controls. Any later node role requires a separate experimental feature flag and explicit owner enablement.

## II. Core, memory and task management

### 6. MVP memory structure and storage

For v0.1 use three memory levels only: short-term dialogue history; long-term owner facts; project memory for the current task/context. Knowledge base, archive and separate agent memory are post-MVP. PostgreSQL is authoritative server persistence. Client-side SQLite, if used, is limited to permitted cache, drafts and bounded outbox state; it is not a local Mother Core or authoritative shared-memory store. Prefer a maintained option such as `sqlite-vec` only for an explicitly approved client-local retrieval need after evidence review. Do not introduce a separate vector DB for v0.1. Do not select `sqlite-vss` as the new default; if already used, record a migration plan.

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

### 13. Owner-only local credential vault

The owner approves an owner-only personal credential vault as an Android Stage 1 local capability. It may manage passwords, API keys, tokens and cryptographic key references without a connection to Mother Core or to the public internet. The vault is device-local by default and is not automatically synchronized to the server or other devices.

Protect vault records with full-database encryption (SQLCipher target) and Android Keystore-backed key protection; biometric unlock is a convenience mechanism, not the only recovery method. A separately generated recovery mechanism and explicit encrypted export are required. Never store raw secrets in ordinary memory, project context, prompts, model context, logs, analytics or synchronization payloads. The Model Router may receive a narrowly scoped secret handle only where a trusted adapter must use a credential; raw secret material is never passed to a model.

This decision supersedes the earlier statement that GLAFIRA must not provide a personal password vault in MVP. It does not approve shared/team/family vault access, remote administration of vault secrets, or automatic cloud backup.

### 14. Vault ownership boundary

The local credential vault is controlled only by the owner on the enrolled device. No shared/team/family access, administrator override or server-side plaintext copy is implied. Cross-device vault synchronization is off by default and requires a separately reviewed end-to-end encrypted protocol and explicit owner opt-in.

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

MVP uses simple accounting: model tokens, errors, latency, fallback events and budget per task/user/device. PostgreSQL on server Mother retains authoritative durable history; Redis is transient/hot state only. Client SQLite, if used, may retain permitted local UI/cache/draft/outbox data but is not authoritative accounting history. Do not build a complex multi-provider quota platform while the initial approved provider/model set remains limited.

### 21. Fallback behavior

Automatic fallback is allowed only among pre-approved models/runtimes. Never download or select arbitrary internet models automatically. Log fallback and show the user when capability/quality is materially degraded.

### 22. Durable task execution

Every durable server task needs a state machine, checkpoint, idempotency key, timeout, retry count and safe resume after process restart. PostgreSQL in server Mother is the authoritative task store; Redis alone is not durable task storage. Client-side pending submissions are not accepted durable tasks until the server commits them.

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

RRS is a separate future layer, not part of GLAFIRA v1.0 active scope. It remains frozen until Stage 1 acceptance of the server-hosted Mother Core and both authenticated clients (Android and Server Desktop), followed by explicit v1.0 scope reopening.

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

Android and Server Desktop do not have identical feature sets. Android is a lightweight user-facing client for chat, supported account/service views, device integrations and bounded device-local inference/tasks. Server Desktop is a full desktop client with ordinary desktop functionality plus approved server-administration modules for models, devices, tasks, backup, metrics, bots, logs and authorized administration. Server-hosted Mother Core owns authoritative policy, shared state and orchestration. Android may keep permitted local UI/cache/draft state but does not contain an authoritative local Core or task scheduler.

### 48. Stage 1 client/server acceptance suite

Acceptance covers Android and Server Desktop installation/registration, authenticated connection to server Mother, server outage behavior, permitted local drafts/cache, reconnect, durable acknowledgement, idempotent reconciliation and no data loss. Server-owned tasks and operations remain pending/unavailable during outage; clients must not fabricate authority. Where corresponding services are enabled, verify authoritative balance and VPN entitlement behavior. Include battery/thermal guards, crash/ANR checks, server recovery and CI/device-lab automation.

### 49. Minimum Android device

Realme 8i (RMX3151, 4 GB RAM, Android 13) remains the minimum reference device, or an objectively equivalent low-end device. Establish performance, memory, battery and thermal budgets. Disable local LLM or degrade to server-only/intent fallback when device limits are exceeded.

## X. Products, roles and commercial boundaries

### 50. Internal Kadrovik

When later reopened, Internal Kadrovik manages agents and nodes: enrollment, capabilities, trust evidence, task routing, honeypot, quarantine, verification and audit. It does not manage real-world organization HR, recruitment, hiring/firing or employee KPIs. WS14 remains frozen until v1.0.

### 51. Initial roles

The currently approved role set uses coder, tester and reviewer only. A system orchestrator may exist internally but is not a user-facing specialist role. Lawyer, doctor, accountant, SMM, commercial director and medical/scientific consultant roles are later products/features, not MVP roles.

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
