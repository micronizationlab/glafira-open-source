> **Current Stage 1 decision — 2026-12-08:** ADR-0010–ADR-0016 are the controlling owner-accepted decisions for Stage 1. They supersede conflicting Stage 1 topology/deployment statements throughout this historical ADR. Stage 1 is Windows Server Desktop (Tauri shell) + separate Python 3.12/FastAPI Core Lite + SQLite as the sole shared-data authority, with Android as an authenticated client. No separate server, PostgreSQL, Redis/Valkey, Docker, Ollama or LLM is required for Stage 1. Full Mother Core/PostgreSQL and server model runtime are Stage 2. Compatible security, operation-log, idempotency, durable-ACK, tombstone, device-trust, model-router and recovery requirements remain applicable only where consistent with ADR-0010–ADR-0016. This notice does not claim implementation.
>
> Normative references: [ADR index](README.md), [ADR-0010](0010-stage1-authority-model.md) and [ADR-0015 — Stage 2 migration boundary](0015-temporary-component-policy.md).


# ADR-0007 — Core, Server, Bridge, Security and Release Decisions

> **Historical decision record:** the original Stage 1 server-hosted Mother/PostgreSQL topology and the 2026-12-05/06 server-deployment clarifications below are superseded by ADR-0010–ADR-0016. Preserve this material for traceability; do not use conflicting statements as current Stage 1 implementation instructions. Compatible security, privacy, synchronization and recovery constraints remain in force only where the later ADRs retain them.


## Historical Stage 1 autonomy and server-deployment proposal — 2026-12-06 (superseded by ADR-0010–ADR-0016)

This latest owner decision supersedes conflicting physical-hosting, outage, local credential-vault, model-routing and recovery-objective statements in this ADR and related ADRs/specifications. Historical text remains for traceability only.

### Initial physical deployment

The initial Stage 1 server node is the owner's own computer. It hosts the server-side Python 3.12/FastAPI Mother Core, the logical Server Bridge/Sync API boundary, PostgreSQL, the self-hosted Ollama model runtime, approved model weights, server memory and isolated worker workspaces. Redis/Valkey is optional and ephemeral; it is not required for the initial single-computer deployment and never owns durable state. The Server Desktop client may run on the same computer but is a separate client process; it does not host or supervise Mother Core. No rented server or paid cloud/GPU service is a Stage 1 dependency. Exact host OS, hardware capacity and process supervisor remain measurement/configuration gates, not assumptions.

### Three connectivity states

Connectivity is represented by two independent signals: internet availability and Mother-server reachability. The application must not collapse them into one generic online/offline flag.

1. **Mother server reachable:** authenticated Bridge access is available; server-authoritative tasks, shared memory, project state, policy and multi-model inference may run on the owner's computer.
2. **Internet available, Mother server unreachable:** Android remains useful through local capabilities: owner-only credential vault, local settings, notes/drafts, permitted local files and Android OS-authorized personal-device operations. A locally installed llama.cpp model may perform explicitly local tasks. Cached server data is read-only and freshness-labelled; server-dependent operations remain pending in the durable outbox.
3. **No internet and no Mother server:** the same permitted local capabilities remain available; local inference works only if its model is already installed and device resources permit it. Pending server operations are retained for later reconciliation.

A client never becomes an alternative authoritative Mother Core during either outage state. Local device operations and local vault changes are authoritative only within their device-local domain; they do not mutate server-owned identity, permissions, task lifecycle, shared memory or audit.

### Owner → Device → Session → Permission → Operation

- **Owner:** the root personal account and final authority for enrollment, revocation and privileged policy.
- **Device:** a registered device with a random installation identity and device keypair; hardware identifiers are not used as persistent identity. Enrollment requires owner authorization.
- **Session:** short-lived, revocable, bound to owner + device + issued scope and expiry. Refresh/revocation is server-controlled.
- **Permission:** explicit action/resource/scope with expiry and risk class. Default deny; revocation and expiry block future server operations.
- **Operation:** typed, schema-versioned, bounded and idempotent; it carries stable operation and idempotency identifiers. Server authorization is rechecked at execution/commit time, not only when the client queues the operation.

Device-local vault access and Android phone operations use local owner unlock plus the relevant Android OS permission. They do not imply a server session or server privilege. Models never receive raw passwords, API keys, session tokens, private keys or recovery material. Secret use is mediated by a narrowly scoped trusted adapter and audited without logging secret values.

### Idempotency and retry validity

Contracts v1 remains the compatibility baseline. Contracts v2 requires Idempotency-Key on every mutating operation. A successful 202 response returns a durable operation receipt with operation_id and a Location; clients can recover a lost response by looking up the same idempotency_key. The initial retry-validity window is 90 days, aligned with the approved synchronization-journal retention. Server idempotency outcomes are retained for at least 90 days. After expiry, clients must not replay an uncertain operation automatically; they reconcile first and require owner review or an explicit new operation.

### Model and execution policy

Qwen2.5-14B-Instruct is the primary general-purpose server model. Qwen2.5-Coder-14B and Qwen2.5-Coder-7B are approved specialized profiles. Model Router is mandatory; Core does not call a model/provider directly. Owner-configurable specializations may be reassigned in settings. The server runtime must support at least two concurrent approved model workloads when host resources permit; more models may be installed and selected without an architecture-level fixed count. Ollama is the accepted server runtime; llama.cpp is the optional Android-local runtime. All enabled model artifacts require provenance, immutable revision/digest and license review. External APIs are disabled by default and require explicit owner enablement; no silent cloud fallback.

The deterministic Core skeleton must operate without LLM availability. Vector indexes are rebuildable derived data; source records remain authoritative. Redis/Valkey remains transient-only. The Core remains a modular monolith with explicit module data ownership and interfaces; microservices are not introduced without measured need.

### Recovery and Android lifecycle

Initial recovery objectives are **RPO ≤24 hours** and **RTO ≤8 hours** for the owner-operated server. These are approved engineering targets, not proven service guarantees; restore drills must measure and report actual recovery point/time before production claims. Android background work scheduled through WorkManager is best-effort and may be delayed by Android/Doze/OEM policies. A qualifying long-running, user-visible transfer or operation may use a Foreground Service with its required notification and stop/cancel behavior; this is not a general bypass of background restrictions.

## Historical Stage 1 topology decision — 2026-12-05 (superseded by ADR-0010–ADR-0016)

This section records the topology accepted on 2026-12-05. It was superseded for Stage 1 on 2026-12-06 by owner-accepted ADR-0010–ADR-0016. The bullets below are preserved as decision history only; they are not current implementation instructions:

- **Two user-facing Stage 1 applications:** GLAFIRA Android and GLAFIRA Server Desktop.
- **Server runtime:** GLAFIRA Mother main Core, the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces run on the server.
- **Server Desktop:** a full desktop client with every ordinary GLAFIRA Desktop user-facing capability plus additional server-administration modules and interfaces.
- **Future ordinary Desktop:** a build/profile from the same modular codebase with server-administration modules excluded. It is not a separate Stage 1 app.
- **No client-hosted Mother sidecar:** the owner's own computer is the initial physical server node and hosts Mother Core as a separate server process. Mother Core is not hosted inside the Server Desktop client process. The server is execution infrastructure, not a third user-facing application.

The following earlier details are therefore superseded unless a new owner-approved decision restores them: Mother Desktop supervising a local Python/FastAPI Core sidecar; Windows Job Object ownership by the Server Desktop client; two independent client-local authoritative cores; and model placement that treats the owner's computer as merely a client rather than the initial server node. The owner's computer runs the server role as a separate process; Android and Server Desktop do not host Mother Core.

The server-hosted Mother must be the authoritative execution and policy boundary for server-side tasks. Android and Server Desktop are clients and must not make themselves authoritative by UI state. Authentication, device trust, scoped authorization, encrypted transport, audit, server process supervision, durable storage, model lifecycle, container/workspace isolation, Bridge contracts and offline behavior require explicit server-compatible implementation specifications and tests. In particular, do not infer that the old loopback-only sidecar transport is suitable for Android-to-server or Desktop-to-server connectivity.

This topology decision does not select or rename the three models, specify server hardware/OS, or claim that any server runtime/API/model/container/storage feature is already implemented. Existing security, encryption, backup and agent-isolation requirements remain applicable only after their boundaries are mapped to the server-hosted architecture and validated; no secret, security or production implementation is authorized by this documentation change.

- **Status:** Accepted by project owner
- **Date:** 2026-12-05
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Open Source
- **Supersedes/refines:** unresolved or conflicting implementation choices in the Owner Decision Queue and architecture proposals. Decisions 40, 20–22 and 39 are operationally refined by [ADR-0008](0008-privacy-backup-remote-access-and-contribution-governance.md). ADR-0006 remains normative for the v1.0/RRS freeze and decisions 1–54. ADR-0005 preserves the historical Android + Mother Desktop local-test decisions and the retained Android-only 1 MiB outbox / server-owned 90-day journal policy constraints in its 2026-12-05 supersession section; its former local-Core topology and Mother Desktop journal location are not Stage 1 authority.

## Purpose and historical implementation boundary

This ADR preserves the owner's earlier 40-answer decision record and the expert recommendations supplied during review. **It is not a standalone source of current Stage 1 implementation instructions.** Sections describing server-hosted Mother Core, PostgreSQL, server model execution, server-side identity or remote client connectivity are historical proposals superseded by owner-accepted ADR-0010–ADR-0016. In the remaining sections, apply only individual security, privacy, synchronization, recovery or product constraints that are explicitly retained or restated by ADR-0010–ADR-0016; where there is any conflict, the later ADRs control. This ADR does not prove that any described component, integration, security control or workflow is implemented. The Implementation Register remains the source of truth for executable status.

The three apparent answer differences are resolved as follows:
- Backup provider: Yandex Disk first for the initial Russian-focused integration; Google Drive next. Provider adapters remain replaceable.
- Accessibility: baseline accessibility is required in MVP; a full WCAG 2.2 AA audit is a later v0.2 gate.
- Windows: Windows 10 is the MVP minimum only at a specifically tested build; Windows 11 is supported only after the relevant test matrix passes.

## I. Historical server-hosted Mother proposal — superseded for Stage 1

### 1. Historical server-hosted Mother Core proposal (not Stage 1)

The authoritative GLAFIRA Mother main Core runs on the owner's own computer in its server role. It is a separate server process, not launched, supervised or hosted as a sidecar by the GLAFIRA Server Desktop client. The owner may run both processes on the same physical computer without merging their identities or responsibilities.

The owner-operated computer owns the execution lifecycle, policy boundary, durable task state and server-side service availability. The exact OS, hardware capacity and process supervisor require inventory and reproducible operational tests. Tauri does not supervise the Stage 1 Mother Core.

The earlier local user-session sidecar design below is retained only as historical design context and is superseded for Stage 1. It must not be implemented as a Stage 1 dependency.

### 2. Historical Core deployment boundary

In the superseded server-hosted proposal, Stage 1 was described as having one authoritative Mother Core, with Android and GLAFIRA Server Desktop connecting as authenticated clients. This is not the current Stage 1 topology; use Windows Core Lite + SQLite and the Bridge boundary in ADR-0010–ADR-0016.

The owner's computer is the initial server host. Android and Server Desktop connect to that server as authenticated clients. Do not create independent client-local authoritative Mother Core instances or silently fail over server authority. Local Android capabilities—including the owner-only credential vault, OS-authorized phone operations, local settings and local inference—remain available when the server is unreachable, but they do not become shared/server authority.

### 3. Historical server platform proposal

The server is execution infrastructure for Stage 1, not a third user-facing application. The initial physical ownership/location is resolved as the owner's own computer. Its exact OS, CPU/GPU/RAM/storage, container runtime and process supervisor remain subject to inventory, compatibility tests and reproducible validation.

### 4. Historical data-authority proposal

The server-hosted Mother Core is authoritative for server-side identity, device trust, credentials, permissions, task lifecycle, memory and project data, agent execution, audit and other domain state assigned to the server. Security- and economic-critical records use authorized append-only/idempotent domain transitions and explicit compensating events where correction is required; they are never generic client-side CRDT/LWW data.

Android and Server Desktop own client-local presentation state, drafts, bounded outbox records and explicitly local device domains. Android additionally owns its local credential vault and local phone-operation state; these remain device-local and are not automatically synchronized. Server-owned identity, device registry, sessions, permissions, task lifecycle, shared memory/project state, model orchestration and audit remain authoritative only on Mother Core. Every synchronized domain declares its owner, permitted client writes, conflict policy and offline behavior.

### 5. Historical client behavior during server outage

When Mother Core is unreachable, clients distinguish (a) internet available but owner server unreachable and (b) both internet and owner server unavailable. In both states Android may use its owner-only local credential vault, local settings, notes/drafts, permitted local files and Android OS-authorized phone capabilities; an installed local llama.cpp model may perform explicitly local work. Cached server data is read-only and freshness-labelled. Server-owned tasks, shared memory mutations, identity/session/permission administration, server inference and other server-authoritative operations remain pending or unavailable. Clients never claim server completion and never promote local state to shared authority. On reconnection, clients reauthenticate, revalidate device/session/permissions and reconcile queued operations idempotently.

## II. Bridge and synchronization

### 6. MVP replication protocol: versioned Operation Log + tombstones

Use a versioned Operation Log + tombstones as the Stage 1/MVP replication protocol. Do not require a CRDT library or introduce an unverified bespoke CRDT. A maintained CRDT may be evaluated later for a concrete collaborative-editing domain only after upstream, license, maintenance, security, encryption, migration, deletion and conflict behavior are verified.

Each operation envelope defines stable event_id, aggregate_id, event_type, schema_version, user_id, device_id, authorization scope, creation time, logical/causal clock, payload or content reference, payload hash, signature/integrity metadata, causation_id, correlation_id and tombstone/retention metadata. Delivery is at-least-once; receivers validate authorization, schema, signature/integrity and domain invariants, then apply operations idempotently. Wall-clock time alone does not resolve concurrency.

Domain policy: dialogue/history is append-only; settings merge only explicitly independent fields; memory/project context merge only where a tested rule is safe, otherwise preserve both versions for owner resolution; tasks use authorized state-machine transitions; security, identity, credentials, device trust, permissions, quarantine, audit and economic/entitlement state use authoritative domain transitions and append-only/idempotent records, never ordinary client CRDT/LWW.

### 7. Conflict resolution

Apply the versioned operation-log protocol and domain-specific policy. Preserve concurrent dialogue events; merge settings only under explicit field rules; merge memory/project context only where tested safe, otherwise preserve both versions and expose an owner-resolvable conflict. Task lifecycle uses authorized state transitions. Security/economic state is handled only by its authoritative domain service, never client-side merge.

Mother may present unresolved conflicts to the owner but must not silently overwrite concurrent Android changes. ADR-0005's Mother coordination role does not authorize unconditional Mother-wins replacement.

### 8. MVP synchronization scope

Synchronize structured records: dialogue, memory facts, settings, project context, task status and attachment metadata. Do not move large binary payloads through the base synchronization layer.

Files, images, audio and large documents are later work requiring content-addressed storage, deduplication, quotas, encryption and separate conflict/retention policies. Their metadata may be synchronized in MVP without transferring the payload.

### 9. Deletions

Use tombstones in active replication. A deletion record carries stable entity/change identity, origin device, logical timestamp/causal metadata and deletion metadata. Tombstones prevent deleted records from reappearing during reconnect or merge.

Sensitive-data deletion may additionally require key rotation or crypto-shredding where the storage design supports it. Backup purge follows its own retention/deletion policy; backup copies must not silently reintroduce deleted active records.

### 10. Incompatible versions

MVP fails closed when a major contract or schema version is incompatible: pause affected synchronization and clearly require an update or supported migration. Never silently discard or reinterpret changes. Multi-version/N-1 compatibility and graceful degradation are later work backed by real compatibility tests.

## III. Owner memory and data

### 11. Long-term memory retention

Long-term owner facts are retained until the owner explicitly deletes them in MVP. Design for future category-based retention, TTL, archive, export and deletion policies, but do not enable automatic expiry before usage patterns and legal requirements are understood.

### 12. Memory provenance

Every stored fact should carry, as applicable: fact content, type/category, source/provenance, origin device, creation/update timestamp, model/version, confidence, sensitivity class, consent state, synchronization status and change history. A provenance hash may be used where it adds verifiable integrity. Metadata must not be treated as proof that a fact is true.

### 13. Memory deletion

Delete the active fact and propagate a tombstone to synchronized devices. Apply backup purge according to the declared retention policy. Audit may retain only minimal deletion metadata (record ID/hash, actor, time and reason), not the deleted content, when the owner requests full deletion. Any legal hold must be a separate, explicit and legally reviewed mechanism.

## IV. Security, encryption and pairing

### 14. Local encryption architecture

Use envelope encryption: a high-entropy random data-encryption key (DEK) encrypts data; a key-encryption key (KEK) derived with Argon2id from a strong owner secret protects the DEK. Use platform secure storage (DPAPI/Credential Manager, Android Keystore, macOS Keychain, Linux Secret Service) to protect device-bound key wrappers, not as the sole data-encryption design.

A short numeric PIN alone must not be treated as a high-entropy recovery secret. Provide a separately generated recovery key, key rotation and clear loss-of-recovery warnings. Define rate limits and memory-hard derivation parameters through security review and platform benchmarks.

### 15. SQLite encryption

Target full-database encryption using SQLCipher with Room on Android, subject to the mandatory acceptance gate in the owner-approved refinement below. Do not claim full at-rest encryption until representative performance, migration, WAL/journal/temp-file, FTS/index, backup/restore, key rotation/recovery and crash-safety tests pass on the minimum supported device (including Realme 8i). Until then, an explicitly labelled interim fallback may use AES-GCM field-level encryption for sensitive fields with Android Keystore-protected keys, OS-protected app storage and encrypted exports/backups. This fallback is partial protection, not full-database encryption; metadata, schema, sizes, indexes and access patterns may remain visible. Keys must not be stored in the database or beside backups.

### 16. Multi-device keys

Each device has its own device keypair and revocable identity. Use controlled pairing/session key establishment, per-device wrapping of shared data keys, key rotation and revocation. Do not use one shared long-lived secret across all devices.

### 17. Owner authentication

Require app-level GLAFIRA authentication in addition to OS login: PIN/password with biometric convenience unlock where supported. Include rate limiting, lockout policy, explicit logout, session revocation and recovery-key-based recovery. Biometrics may unlock a locally protected key but do not replace recovery material.

### 17.1. Owner–device–session–permission–operation chain

The security model is explicitly ordered as **Owner → Device → Session → Permission → Operation**. Owner enrollment is the root trust decision. A Device is enrolled with a random installation identity and device keypair after owner authorization; do not use IMEI, serial number, MAC address or other hardware-derived identifiers. A Session is short-lived, revocable and bound to the owner, device, scopes and expiry. A Permission grants only an explicit action/resource/scope and expires or is revoked independently. An Operation is typed, schema-versioned, bounded and idempotent, with stable operation and idempotency identifiers.

The server revalidates session, device trust, permission and domain invariants at operation execution/commit time. Queuing while offline does not grant permission; revocation/expiry causes rejection on reconnect. Android-local vault access and OS-authorized phone operations require local owner unlock and Android OS permission, not a server session. Model output cannot grant permission. Models never receive raw passwords, API keys, session tokens, private keys or recovery material; secret use is mediated by a narrowly scoped trusted adapter.

### 18. Android–Mother pairing

Use QR-based pairing with a short-lived, single-use pairing code as the primary MVP flow. Establish mutual authentication, register the Android device key, require owner consent on Mother, and record pairing/revocation audit events. Manual entry may remain as an accessibility fallback. Remote/LAN transport must use authenticated encrypted channels; certificate pinning is a separately evaluated defense, not a substitute for sound authentication and rotation.

## V. Backup and recovery

### 19. Cloud provider order

Implement a provider-agnostic backup adapter. First integration: Yandex Disk for the initial Russian-focused audience. Google Drive is the next provider. The architecture must not depend on either provider.

All cloud backups use client-side encryption; recovery keys are not stored alongside encrypted backup data in the same cloud account. Minimize metadata, require explicit consent and support deletion/revocation.

### 20. Backup schedule

MVP: daily scheduled backup, manual backup and backup before critical update, schema migration or destructive restore operation. Backup must run asynchronously without blocking the UI. Event-driven/continuous backup is deferred until change capture and load behavior are stable.

### 21. Backup retention

Historical baseline refined by ADR-0008: MVP retains 14 automatic daily snapshots plus 3–5 bounded manual snapshots, with a storage governor and owner warning/confirmation before manual-snapshot cleanup. Tiered daily/weekly/monthly GFS retention remains later work. Perform periodic restore tests; a backup not proven restorable is not accepted as verified.

### 22. Recovery objectives

The owner-approved initial server recovery targets are **RPO ≤24 hours** and **RTO ≤8 hours**. These are engineering targets, not claims of demonstrated availability. Instrument backup size, creation duration, restore duration, failure rate, integrity/corruption detection, key-recovery behavior and network dependence. Repeated clean-environment restore drills must measure actual RPO/RTO; production readiness cannot be claimed from target values alone.

## VI. AI, models and tools

### 23. Historical server model placement and routing proposal — superseded for Stage 1

The owner's computer hosts the self-hosted Ollama runtime and approved Qwen model profiles alongside Mother Core. Qwen2.5-14B-Instruct is the primary general-purpose model; Qwen2.5-Coder-14B and Qwen2.5-Coder-7B are specialized coding profiles. Model Router selects by task, owner-configured specialization, privacy policy and measured resource availability. It supports at least two concurrent model workloads when host capacity permits and does not impose a fixed architecture-level model count. The owner may reassign model specializations in settings. Each enabled model has a pinned revision/digest, provenance and license record.

Core uses only the provider-neutral Model Router contract. The deterministic Core skeleton starts and operates without any model. External model APIs are disabled by default; no silent provider fallback or prompt egress is allowed. An external adapter may be enabled only by explicit owner decision with task-scoped data-sharing, secret isolation, budget and audit controls.

### 24. Android model insufficiency and local inference

Android may use the optional llama.cpp runtime for explicitly device-local tasks when the model is installed and resource checks pass. Compact models around 1B parameters are the target; the already selected Qwen2.5-1.5B artifact is a conditional exception requiring passing memory, thermal, battery and stability tests on the minimum Realme 8i profile. Android local inference is not a local Mother Core and cannot execute or confirm server-owned tasks. When a task requires the server model set and the server is unreachable, preserve it as pending or explain the degraded mode. Never silently send Android content to an external provider.

### 25. Model distribution

MVP models are downloaded manually from allowlisted, verified sources. Verify checksums/signatures where supplied, record exact revision, license, size and provenance. Do not silently download or bundle model weights. A curated model catalog is later work.

### 26. New model onboarding

Run candidate models in an isolated evaluation environment before proposing them to the owner. Evaluate Russian-language quality, coding, structured output, latency, memory/VRAM, safety, license and regression against golden tasks. Owner approval is required before enabling a model in the trusted allowlist. No automatic activation.

### 27. Tool integration contract

MVP uses an internal typed tool contract with explicit input/output schemas, permissions, timeouts, policy gate and audit. MCP may be added later through an adapter; it is not a Core dependency for MVP.

## VII. Tasks and agents

### 28. Worker placement

Isolation is capability-dependent. Agents limited to typed in-process operations that cannot execute arbitrary code, access unrestricted files/network or invoke host tools may run as bounded asyncio tasks or restricted worker processes inside Core. Any agent allowed to execute shell/code, install dependencies, access repositories, call tools, use network, write patches or touch external systems must run in a separate process or container with explicit CPU, memory, timeout, filesystem, network-egress and secret scopes. Coding agents use disposable repository workspaces/copies, no production database or payment keys, no broad personal-data access, network allowlists, bounded retries and artifact-based result handoff. Windows starts with Job Objects and least-privilege process tokens; Linux uses cgroups plus a validated filesystem/network sandbox; macOS requires a separately validated sandbox strategy. Model output cannot grant itself capabilities; all execution is policy-checked and audited.

### 29. Retry policy

MVP uses fixed retry caps by task type, explicit timeout and maximum attempts, with exponential backoff where appropriate. Per-user/device/model budgets, circuit breakers and adaptive retry policy are later work.

### 30. Interrupted tasks

Tasks require durable state machine, checkpoints, idempotency keys and step logs. Resume from the last confirmed checkpoint. For irreversible or side-effecting steps, require a defined compensation/rollback strategy or HUMAN_HOLD before continuing. Never blindly replay an uncertain side effect.

### 31. HUMAN_HOLD

HUMAN_HOLD is reserved for explicit high-risk classes, including financial, legal, dangerous or irreversible operations, token or entitlement changes if later activated, key rotation, destructive backup restore, external provider transfer involving sensitive data, production deployment, device ban/quarantine, release of sensitive OSINT reports if later approved, and irreversible system/file operations. Ordinary permitted workflow steps must not trigger repeated approval prompts. The permission matrix remains authoritative and must enumerate action classes.

## VIII. Server Desktop UI

### 32. Frontend

Use React + TypeScript + Vite in the Tauri 2 GLAFIRA Server Desktop client shell. Add Zod for runtime input/API validation, TanStack Query for server state and caching, and React Hook Form or a reviewed equivalent for forms. Provide routing, error boundaries, explicit loading/empty/error states, feature flags, shared design tokens, light/dark themes and an accessibility baseline. Use Vitest, Testing Library, Playwright and MSW for UI/component/e2e/API-mock tests. Server Desktop is an AI-platform client and administrative control plane with dashboards, tables, filters, pagination, entity details, task queues, health/status views and audit events—not merely a chat window. All privileged actions are enforced by server Mother; hiding a control in the UI is not authorization. Pin and audit exact dependencies; keep privileged operations behind narrowly scoped Tauri commands.

### 33. Themes

Provide light and dark themes from the beginning using design tokens/CSS variables. Ensure semantic colors and contrast work in both themes. High-contrast/accessibility themes may follow, but tokens must not hard-code theme-specific assumptions.

### 34. Accessibility

MVP acceptance includes keyboard navigation, visible focus, semantic controls, readable contrast, screen-reader labels and status communication that does not rely on color alone. A full WCAG 2.2 AA audit is a v0.2 goal; do not claim conformance before audit evidence exists.

### 35. Language

Russian is the MVP language. UI strings, prompts, errors, documentation and tests are Russian-first. Build i18n readiness from the start using locale keys and locale-aware date/number formatting. Add English after the product stabilizes.

## IX. Distribution, updates and governance

### 36. Android distribution

MVP distribution is a signed direct-install APK with version, checksum, signing identity and clear installation/update instructions. Store publication (Google Play/AppGallery or others) is later work after product and policy stabilization. Any AAB/store artifact is subject to the relevant store release gate.

### 37. Server Desktop updates

Use the accepted Tauri signed updater design. Auto-download is permitted; installation requires explicit owner confirmation in MVP. Show version and changelog, verify signature and artifact integrity, and preserve signed rollback/recovery. Critical security fixes may use an expedited confirmation flow but not silent installation.

### 38. Windows support

Windows 10 is the minimum MVP target only at a concrete build proven by CI and real-device tests, including Tauri 2, WebView2, installer and updater. The Python Core runtime is server-side and is not bundled into or supervised by the Windows client. Windows 11 is a target after its own test matrix passes. Publish the exact supported build matrix; do not claim generic Windows 10/11 support without evidence.

### 39. Project license

Select Apache-2.0 as the project-level license direction. Before publishing the LICENSE file and distributing releases, complete exact direct/transitive dependency compatibility and notice review. Avoid GPL/AGPL contamination of the core unless a separately isolated component and distribution model are explicitly reviewed. Decide DCO/CLA contribution controls before accepting substantial external contributions. This decision does not grant rights to third-party dependencies or model weights.

### 40. Diagnostics and telemetry

MVP diagnostics follow the retention classes, pipeline-level redaction, encryption, metadata-first tool logging and temporary debug-capture policy in ADR-0008. Logs are local with manual export; crash reporting or remote telemetry is opt-in. Do not send owner logs to a central server by default. Centralized observability is later work requiring explicit privacy policy, consent, aggregation, access/deletion controls and data-residency review.

## Follow-up implementation constraints

1. Update the Owner Decision Queue so resolved items are not asked again; retain genuinely unresolved questions only.
2. Reconcile ADR-0001/0002, ADR-0005, Mother Desktop specification, Core/Server topology, sync semantics, model routing, backup, security and distribution documents against this ADR. Where an older proposal conflicts, this ADR governs for the decisions above; preserve historical text only when clearly labelled superseded/proposal.
3. **Historical 2026-12-05 direction — superseded for Stage 1 by ADR-0010–ADR-0016:** the earlier proposal placed Mother Core, models, memory/storage and isolated workspaces on a server, with Android and Server Desktop as clients. Do not implement this topology for Stage 1. The current Stage 1 topology is Windows Server Desktop + separate Python Core Lite + SQLite, with Android as an authenticated client; full Mother Core/PostgreSQL is Stage 2.
4. Update the Implementation Register only for documentation status; do not mark any runtime feature implemented without executable evidence and tests.


## Historical implementation refinements (2026-12-04) — ADR-0009 (superseded for Stage 1 by ADR-0010–ADR-0016)

**HISTORICAL / NON-NORMATIVE for Stage 1.** These refinements were written for the earlier server-hosted proposal. ADR-0010–ADR-0016 now define the Stage 1 Windows Core Lite + SQLite topology. Preserve only individual requirements that remain compatible with those later ADRs; do not use this section's server-hosted Mother statements as implementation instructions.

### Historical Mother Desktop ↔ local Core transport — superseded for Stage 1

The loopback HTTP/SSE transport and per-launch sidecar secret described in the historical local profile do not define the Stage 1 client/server protocol. Stage 1 requires a separately specified authenticated remote API, encrypted transport, scoped authorization, replay protection, request limits, audit and lifecycle semantics. Do not expose the old loopback sidecar transport to Android or Server Desktop, and do not treat it as an implementation of the server API.

### Historical Windows process lifecycle — superseded for Stage 1

Tauri does not supervise or own the Stage 1 authoritative Mother Core. The server process lifecycle and recovery mechanism must be designed for the selected server deployment environment. Windows Job Object supervision applies only if a separately approved future Windows-local Core profile is introduced; it is not a Stage 1 requirement.

### Durable synchronization acknowledgement

A sender removes an operation from its durable outbox only after a per-event ACK confirms durable commit on the receiver. A transport receipt is not an ACK. Before ACK, the receiver authenticates and authorizes the operation, validates schema/signature/domain invariants, deduplicates by stable event_id, transactionally commits the event and required state, then returns the committed event ID and optional cursor/resolved state. Delivery is at-least-once; processing is idempotent. If ACK is lost or outcome is unknown, retain and retry the same event ID. Batch ACKs identify every committed event. Outbox behavior includes bounded exponential backoff with jitter, retry budget/attempt cap, dead-letter/quarantine state, visible pending/retrying/failed/synced status and cursor/watermark/hash reconciliation. Cancellation after transmission requires a cancel/tombstone operation; unknown outcomes cannot be silently erased. Cancellation before first transmission may remove a local pending event where domain rules permit.

### Server Desktop frontend dependencies and quality baseline

The React + TypeScript + Vite baseline includes Zod, TanStack Query, React Hook Form or reviewed equivalent, routing, error boundaries, loading/empty/error states, feature flags, design tokens, light/dark themes and accessibility baseline. Tests use Vitest, Testing Library, Playwright and MSW. Exact package versions and component libraries remain subject to dependency/license/security review.

### SQLCipher acceptance gate

SQLCipher + Room is the full-database encryption target, not a completed or release-verified feature. The gate requires representative data (at least 5,000 records), realistic read/write and index workloads, migration from plaintext, crash recovery, WAL/journal/shared-memory/temp/FTS/index inspection, backup/restore, corrupt-backup rejection, key rotation/recovery and performance/thermal/memory evidence on the minimum device. Until the gate passes, AES-GCM field-level encryption for sensitive fields with Android Keystore-protected keys, OS-protected storage and encrypted exports/backups is an explicitly partial fallback. Unrelated benchmark figures are not universal; use measured device evidence.

### Capability-based agent isolation

Simple typed workers without arbitrary code, unrestricted filesystem/network or host-tool access may use bounded asyncio tasks or restricted workers inside Core. Shell/code execution, dependency installation, repository access, network/tool use, patch writing or external side effects require a separate process/container with CPU/RAM/time/filesystem/network/secret scopes. Coding agents use disposable repository copies, no production DB/payment keys or broad personal data, allowlisted egress, bounded retries and artifact handoff. Keep HUMAN_HOLD for high-risk/irreversible side effects.
