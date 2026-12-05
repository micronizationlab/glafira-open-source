# ADR-0007 — Core, Server, Bridge, Security and Release Decisions


## Owner-approved Stage 1 topology supersession — 2026-12-05

This section is the current owner-approved topology and supersedes conflicting statements in this ADR and its incorporated ADR-0009 refinements:

- **Two user-facing Stage 1 applications:** GLAFIRA Android and GLAFIRA Server Desktop.
- **Server runtime:** GLAFIRA Mother main Core, the three owner-selected autonomous language models, persistent memory/data storage, bot containers and isolated workspaces run on the server.
- **Server Desktop:** a full desktop client with every ordinary GLAFIRA Desktop user-facing capability plus additional server-administration modules and interfaces.
- **Future ordinary Desktop:** a build/profile from the same modular codebase with server-administration modules excluded. It is not a separate Stage 1 app.
- **No local Mother sidecar:** the main Mother Core is not hosted inside the Server Desktop process or on the owner's desktop computer. The server is execution infrastructure, not a third client application.

The following earlier details are therefore superseded unless a new owner-approved decision restores them: Mother Desktop supervising a local Python/FastAPI Core sidecar; Windows Job Object ownership of the main Mother process; the local Mother Core as the default execution point; two independent local authoritative cores; and model placement that treats a separately deployed Server as a future optional heavy-execution profile. Do not reinterpret these as implementation tasks for Stage 1.

The server-hosted Mother must be the authoritative execution and policy boundary for server-side tasks. Android and Server Desktop are clients and must not make themselves authoritative by UI state. Authentication, device trust, scoped authorization, encrypted transport, audit, server process supervision, durable storage, model lifecycle, container/workspace isolation, Bridge contracts and offline behavior require explicit server-compatible implementation specifications and tests. In particular, do not infer that the old loopback-only sidecar transport is suitable for Android-to-server or Desktop-to-server connectivity.

This topology decision does not select or rename the three models, specify server hardware/OS, or claim that any server runtime/API/model/container/storage feature is already implemented. Existing security, encryption, backup and agent-isolation requirements remain applicable only after their boundaries are mapped to the server-hosted architecture and validated; no secret, security or production implementation is authorized by this documentation change.

- **Status:** Accepted by project owner
- **Date:** 2026-12-05
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Open Source
- **Supersedes/refines:** unresolved or conflicting implementation choices in the Owner Decision Queue and architecture proposals. Decisions 40, 20–22 and 39 are operationally refined by [ADR-0008](0008-privacy-backup-remote-access-and-contribution-governance.md). ADR-0006 remains normative for the v1.0/RRS freeze and decisions 1–54. ADR-0005 preserves the historical Android + Mother Desktop local-test decisions and the retained Android-only 1 MiB outbox / server-owned 90-day journal policy constraints in its 2026-12-05 supersession section; its former local-Core topology and Mother Desktop journal location are not Stage 1 authority.

## Purpose and implementation boundary

This ADR records the owner's 40 answers, reconciled with the expert recommendations supplied during review. The decisions are normative for future implementation. They do not prove that any described component, integration, security control or workflow is already implemented. The Implementation Register remains the source of truth for executable status.

The three apparent answer differences are resolved as follows:
- Backup provider: Yandex Disk first for the initial Russian-focused integration; Google Drive next. Provider adapters remain replaceable.
- Accessibility: baseline accessibility is required in MVP; a full WCAG 2.2 AA audit is a later v0.2 gate.
- Windows: Windows 10 is the MVP minimum only at a specifically tested build; Windows 11 is supported only after the relevant test matrix passes.

## I. Core, Server Mother and client boundary

### 1. Server-hosted Mother Core (Stage 1)

The authoritative GLAFIRA Mother main Core runs on the server. It is not launched, supervised or hosted as a sidecar by GLAFIRA Server Desktop, and it is not an authoritative process on the owner's Windows computer.

The server owns the execution lifecycle, policy boundary, durable task state and server-side service availability. Server process supervision, deployment topology, operating system, packaging and recovery procedure require their own implementation specification and reproducible operational tests. Tauri does not supervise the Stage 1 Mother Core.

The earlier local user-session sidecar design below is retained only as historical design context and is superseded for Stage 1. It must not be implemented as a Stage 1 dependency.

### 2. Core deployment boundary

Stage 1 has one authoritative server-hosted Mother Core. Android and GLAFIRA Server Desktop connect to it as authenticated clients through an explicitly specified remote service boundary.

Do not treat `local`, `lan` and `server` as interchangeable Stage 1 execution profiles. A later local-only Core profile may be evaluated as a separate future decision, but it is deferred and is not required for either Stage 1 client. Do not create independent authoritative Core instances in Android or Server Desktop.

### 3. Server platform

The server is execution infrastructure for Stage 1, not a third user-facing application. The production operating system, hardware, process supervisor, container runtime and deployment topology are not selected by this ADR's topology clarification; they require a separately reviewed deployment decision and reproducible validation.

### 4. Data authority

The server-hosted Mother Core is authoritative for server-side identity, device trust, credentials, permissions, task lifecycle, memory and project data, agent execution, audit and other domain state assigned to the server. Security- and economic-critical records use authorized append-only/idempotent domain transitions and explicit compensating events where correction is required; they are never generic client-side CRDT/LWW data.

Android and Server Desktop own only client-local presentation state and explicitly designated offline drafts/cache/outbox records. Such local state does not become authoritative merely because the server is unavailable. Every synchronized domain must declare its server authority, client write permissions, conflict policy and offline behavior.

### 5. Client behavior during Server outage

If the server is unavailable, Android and Server Desktop may preserve local UI state, cached read-only data and permitted unsent drafts/operations. They must not start a local authoritative Mother Core, silently switch authority to a client, or claim that server-side tasks have executed.

Operations requiring the server remain visibly pending or unavailable until the authoritative Core is reachable. Reconnection must be authenticated, idempotent and must not duplicate side effects.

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

Instrument backup size, creation duration, restore duration, failure rate, integrity/corruption detection and network dependence before setting binding RPO/RTO. Initial engineering targets may be RPO ≤24 hours for local mode and RTO ≤1 hour for basic restore, but these remain provisional until demonstrated by repeatable tests.

## VI. AI, models and tools

### 23. Model placement

All three owner-selected autonomous language models for Stage 1 execute on the server alongside the authoritative Mother Core. The server-side model router selects among them according to explicit task policy, permissions and resource availability.

Android and Server Desktop are clients; neither hosts a replacement authoritative model runtime or silently routes owner data to an unrelated external provider. Client-side offline behavior may use cached information and queued work, but a local model fallback is not a Stage 1 dependency. Exact model identities, revisions, licenses, server hardware and runtime configuration must be taken from the owner's recorded selections and verified deployment manifests; this ADR does not rename or guess them.

### 24. Android model insufficiency

Do not silently send Android content to an external provider. Queue for Server/Mother, defer the task or show a degraded-mode explanation. External provider use requires separate explicit approval, context minimization/PII masking, budget check and audit record.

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
3. Stage 1 topology is GLAFIRA Android + GLAFIRA Server Desktop as the only two user-facing applications. The authoritative Mother Core, three selected models, persistent memory/storage, bot containers and isolated workspaces execute on the server. Both applications are clients. Server Desktop includes ordinary Desktop capabilities plus server administration; ordinary Desktop is a later build profile that excludes server-admin modules. Server infrastructure is not a third app. No local authoritative Core/sidecar is a Stage 1 dependency.
4. Update the Implementation Register only for documentation status; do not mark any runtime feature implemented without executable evidence and tests.


## Owner-approved implementation refinements (2026-12-04) — ADR-0009

These refinements supersede conflicting implementation details above and in ADR-0005/0006 where explicitly stated. They apply to the owner-approved Stage 1 topology of Android + Server Desktop clients and server-hosted Mother Core; they do not restore the historical local-sidecar topology or change the RRS v1.0 freeze.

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
