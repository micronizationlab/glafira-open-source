# ADR-0007 — Core, Server, Bridge, Security and Release Decisions

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Open Source
- **Supersedes/refines:** unresolved or conflicting implementation choices in the Owner Decision Queue and architecture proposals. Decisions 40, 20–22 and 39 are operationally refined by [ADR-0008](0008-privacy-backup-remote-access-and-contribution-governance.md). ADR-0006 remains normative for the v1.0/RRS freeze and decisions 1–54; ADR-0005 remains normative for the current Android + Mother Desktop test topology except where this ADR refines synchronization semantics.

## Purpose and implementation boundary

This ADR records the owner's 40 answers, reconciled with the expert recommendations supplied during review. The decisions are normative for future implementation. They do not prove that any described component, integration, security control or workflow is already implemented. The Implementation Register remains the source of truth for executable status.

The three apparent answer differences are resolved as follows:
- Backup provider: Yandex Disk first for the initial Russian-focused integration; Google Drive next. Provider adapters remain replaceable.
- Accessibility: baseline accessibility is required in MVP; a full WCAG 2.2 AA audit is a later v0.2 gate.
- Windows: Windows 10 is the MVP minimum only at a specifically tested build; Windows 11 is supported only after the relevant test matrix passes.

## I. Core, Mother Desktop and Server

### 1. Mother Desktop local Core

Use the existing Python/FastAPI Core as a **supervised sidecar/local service** launched and managed by Mother Desktop (Tauri 2 + Rust). It is not an unmanaged child process coupled to the UI lifecycle.

Required lifecycle behavior: health checks, watchdog, structured logs, graceful shutdown, bounded restart policy and UI-independent recovery. Development may launch the Python process directly. Production packaging must separate the GUI from the Python runtime and native/model dependencies where practical; do not bundle Python, CUDA and model weights as one opaque monolithic installer. Define a versioned local API and explicit process ownership.

### 2. One Core, multiple deployment profiles

Use one Python Core codebase with explicit profiles:
- `local`: local-only service for Mother Desktop;
- `lan`: service reachable by explicitly trusted owner devices on the local network;
- `server`: separately deployed Server profile.

Profiles may differ by network binding, authentication, storage adapter, feature flags and policy level. Do not fork the Core into separate products. Migration between profiles must use documented, versioned export/import or replication procedures and preserve data authority.

### 3. Server platform

Linux is the primary production platform for a separately deployed GLAFIRA Server. Support systemd and container deployment (Docker/Podman) after reproducible tests. Windows may be used for development or owner-admin scenarios but is not the first-version production target.

### 4. Data authority

Authority is domain-specific, never universally “server wins” or “client wins”.

When a Server profile is deployed, the Core/server domain service is authoritative for security- and economic-critical records, including device trust, credentials, permissions, entitlement decisions, task consensus, quarantine, security audit and any future token ledger. Such records use append-only/idempotent events and explicit compensating events where correction is needed; they are not generic client-side CRDT/LWW data.

Owner-local domains remain local-first: UI preferences, drafts, offline cache, local memory before synchronization and project context. Shared user-owned records use the approved synchronization contract. Every domain must declare its authority, write permissions, conflict policy and offline behavior.

### 5. Mother autonomy during Server outage

Mother Desktop continues operating with its local Core, local persistence, approved local models/fallbacks and durable task/command queue. It may continue local dialogue, memory, settings and permitted tasks.

It must not fabricate server authority. Operations requiring server authority (for example entitlement changes, trust changes, quarantine, ledger postings or server audit commitments) become pending or are blocked until the authoritative Core is reachable. UI must show pending/blocked state clearly. Reconnection must be idempotent and must not duplicate side effects.

## II. Bridge and synchronization

### 6. CRDT implementation

Do not write a bespoke CRDT for MVP. Select a maintained SQLite-compatible implementation only after verifying exact upstream, license, maintenance, security posture, conflict tests, deletion semantics, encryption compatibility, network interruption behavior and schema migration support. If no candidate passes, defer that data class or use a narrow, tested operation-log design; do not label an unverified custom protocol “CRDT”.

Use CRDT/event semantics only for suitable user-owned data. Security/economic ledgers remain append-only authoritative domain records.

### 7. Conflict resolution

First apply valid CRDT merge semantics. Then apply domain-specific policy:
- settings: provenance-aware resolution with auditable ordering where needed;
- dialogue and memory: merge where safe, otherwise preserve both versions and expose an explicit conflict;
- security/economic state: authoritative domain service, never client-side merge.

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

Encrypt the complete local SQLite database using SQLCipher or a comparably reviewed solution. Verify coverage of WAL, journal, temporary files, snapshots, exports and backup artifacts. Field-level encryption may be added later for selective sharing, but does not replace full-database encryption in MVP.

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

Use a predictable router, not opportunistic “whichever device is free” scheduling:
- Android: lightweight local intent/offline capability;
- Mother Desktop: local fallback and owner control;
- separately deployed Server: primary execution for heavy reasoning, coding workers/reviewers and batch tasks when available.

Until Server is deployed and validated, Mother remains the available local execution point. Show route/fallback state and preserve autonomy during outages. Hardware claims (including multi-GPU memory pooling) require workload benchmarks; do not infer aggregate VRAM from NVLink presence alone.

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

MVP worker executes as a module/process managed within Mother/Core, with clear module boundaries, logs and sandboxing for risky operations. A separate Agent application/process is deferred until isolation, scaling or trust-boundary requirements justify it.

### 29. Retry policy

MVP uses fixed retry caps by task type, explicit timeout and maximum attempts, with exponential backoff where appropriate. Per-user/device/model budgets, circuit breakers and adaptive retry policy are later work.

### 30. Interrupted tasks

Tasks require durable state machine, checkpoints, idempotency keys and step logs. Resume from the last confirmed checkpoint. For irreversible or side-effecting steps, require a defined compensation/rollback strategy or HUMAN_HOLD before continuing. Never blindly replay an uncertain side effect.

### 31. HUMAN_HOLD

HUMAN_HOLD is reserved for explicit high-risk classes, including financial, legal, dangerous or irreversible operations, token or entitlement changes if later activated, key rotation, destructive backup restore, external provider transfer involving sensitive data, production deployment, device ban/quarantine, release of sensitive OSINT reports if later approved, and irreversible system/file operations. Ordinary permitted workflow steps must not trigger repeated approval prompts. The permission matrix remains authoritative and must enumerate action classes.

## VIII. Mother Desktop UI

### 32. Frontend

Use React + TypeScript + Vite in the Tauri 2 Mother Desktop shell. Rust-native UI is not the MVP choice. Pin and audit exact frontend dependencies and keep privileged operations behind narrowly scoped Tauri commands.

### 33. Themes

Provide light and dark themes from the beginning using design tokens/CSS variables. Ensure semantic colors and contrast work in both themes. High-contrast/accessibility themes may follow, but tokens must not hard-code theme-specific assumptions.

### 34. Accessibility

MVP acceptance includes keyboard navigation, visible focus, semantic controls, readable contrast, screen-reader labels and status communication that does not rely on color alone. A full WCAG 2.2 AA audit is a v0.2 goal; do not claim conformance before audit evidence exists.

### 35. Language

Russian is the MVP language. UI strings, prompts, errors, documentation and tests are Russian-first. Build i18n readiness from the start using locale keys and locale-aware date/number formatting. Add English after the product stabilizes.

## IX. Distribution, updates and governance

### 36. Android distribution

MVP distribution is a signed direct-install APK with version, checksum, signing identity and clear installation/update instructions. Store publication (Google Play/AppGallery or others) is later work after product and policy stabilization. Any AAB/store artifact is subject to the relevant store release gate.

### 37. Mother updates

Use the accepted Tauri signed updater design. Auto-download is permitted; installation requires explicit owner confirmation in MVP. Show version and changelog, verify signature and artifact integrity, and preserve signed rollback/recovery. Critical security fixes may use an expedited confirmation flow but not silent installation.

### 38. Windows support

Windows 10 is the minimum MVP target only at a concrete build proven by CI and real-device tests, including Tauri 2, WebView2, installer, updater and Python Core runtime. Windows 11 is a target after its own test matrix passes. Publish the exact supported build matrix; do not claim generic Windows 10/11 support without evidence.

### 39. Project license

Select Apache-2.0 as the project-level license direction. Before publishing the LICENSE file and distributing releases, complete exact direct/transitive dependency compatibility and notice review. Avoid GPL/AGPL contamination of the core unless a separately isolated component and distribution model are explicitly reviewed. Decide DCO/CLA contribution controls before accepting substantial external contributions. This decision does not grant rights to third-party dependencies or model weights.

### 40. Diagnostics and telemetry

MVP diagnostics follow the retention classes, pipeline-level redaction, encryption, metadata-first tool logging and temporary debug-capture policy in ADR-0008. Logs are local with manual export; crash reporting or remote telemetry is opt-in. Do not send owner logs to a central server by default. Centralized observability is later work requiring explicit privacy policy, consent, aggregation, access/deletion controls and data-residency review.

## Follow-up implementation constraints

1. Update the Owner Decision Queue so resolved items are not asked again; retain genuinely unresolved questions only.
2. Reconcile ADR-0001/0002, ADR-0005, Mother Desktop specification, Core/Server topology, sync semantics, model routing, backup, security and distribution documents against this ADR. Where an older proposal conflicts, this ADR governs for the decisions above; preserve historical text only when clearly labelled superseded/proposal.
3. Keep current Stage 1 topology unchanged: Android + Mother Desktop each have local Core/SQLite and communicate over Bridge. A separately deployed Server is a supported future deployment profile, not a third app required for the current two-app acceptance test.
4. Update the Implementation Register only for documentation status; do not mark any runtime feature implemented without executable evidence and tests.
