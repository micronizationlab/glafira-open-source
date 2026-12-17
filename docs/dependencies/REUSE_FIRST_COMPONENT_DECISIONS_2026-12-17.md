# GLAFIRA — reuse-first component decisions and next-stage backlog

**Review date:** 2026-12-17
**Reviewed base:** 2a42de35f2809fa640398c3edae0633851b05dc1
**Scope:** Stage 1 / GLAFIRA_041 only; future-stage candidates are recorded without starting 047 or 042.
**Decision rule:** A package is not adopted because it exists. It must be wired into a real application path, preserve GLAFIRA's identity/authority/outbox contracts, pass exact-version/license/security review, and be covered by CI.

## 1. Why we are changing the implementation approach

The project already has a reuse-first policy in AGENTS.md and a Stage 1 component register in docs/dependencies/GLUE_PACK_MVP.md. Earlier implementation waves did not apply that discovery consistently before writing bespoke code. The correction is operational: each new capability begins with repository/source inspection, native API review, accepted dependency review and maintained upstream search. Custom code is justified only for GLAFIRA-specific invariants or a proven integration gap.

A plugin is not a complete feature. It supplies a capability (storage, notification display, update installation, HTTP, scheduling, cryptography); GLAFIRA must still define identity binding, permission checks, operation semantics, secret handling, lifecycle, failure behavior and tests. Blindly loading plugins would add attack surface and duplicate or bypass existing boundaries.

## 2. Existing integrations — do not duplicate

| Capability | Current GLAFIRA implementation | Reuse decision |
|---|---|---|
| Desktop updater | Tauri updater plugin 2.13.3, owner-confirmed update flow, recovery checkpoint before install | Already integrated. Do not add a second updater. Signing and production Core Lite update/rollback gates remain open. |
| Desktop native shell | Tauri 2.13.0, Rust commands, narrow capabilities | Already integrated. Add individual plugins only for a demonstrated use case and least-privilege capability. |
| Core API / DTO validation | FastAPI 0.165.1, Pydantic 2.14.4, Uvicorn 0.55.0 | Already integrated. No second web framework or ORM required. |
| Password hashing / cryptography | argon2-cffi 25.1.0, cryptography 46.0.5, Rust zeroize | Already integrated. Reuse these primitives; do not add passlib/JWT/crypto wrappers without a gap. |
| Android UI / navigation | Compose BOM 2025.01.01, Material 3, Navigation Compose, Lifecycle Compose | Already integrated. No second Android UI framework. |
| Android QR pairing | JourneyApps ZXing Embedded 4.3.0 via Activity Result API | Already integrated. |
| Android durable outbox | GLAFIRA OutboxStore, bounded OutboxSyncWorker, JobScheduler/JobService; owner/device-bound scheduling, persisted retry metadata, receipt verification and quarantine | Existing bespoke code encodes GLAFIRA-specific invariants. Reuse-first does not justify replacing it with a generic sync engine unless equivalence is proven. |
| Model routing | Provider-neutral ModelRouter with opt-in local llama.cpp adapter | Already integrated. Do not add a mandatory model runtime or cloud provider. |

## 3. Candidate evaluation — decision for current 041

### 3.1 Android synchronization and scheduling

| Candidate | License / upstream status | Fit against current code | Decision |
|---|---|---|---|
| SyncForge (github.com/Arsenoal/syncforge) | Apache-2.0; Maven Central 2.0.0 published, repository main reports 2.0.1; Android Room/WorkManager path marked stable by upstream | General entity sync, push/pull, conflict strategies and auth helpers. GLAFIRA already has a custom operation envelope, idempotency key, payload fingerprint, receipt lookup after uncertain POST, bounded retry horizon, quarantine, exact Owner/Device binding and server-side ACK contract. No verified adapter proves these semantics map one-to-one. | Do not integrate into 041 runtime. Record as a future isolated compatibility spike. A generic conflict resolver must never overwrite or merge identity/security operations. |
| AndroidX WorkManager | Apache-2.0; upstream stable 2.12.0 as of 2026-09-23 | Current JobScheduler is a native Android API, persisted, network-constrained, exponentially backed off and guarded by owner/device binding checks. WorkManager is an abstraction over platform scheduling, not an improvement proven by current requirements. | Do not add now. Re-evaluate only if multi-constraint orchestration, chains or testability show a measured gap without weakening current cancellation and binding semantics. |
| AndroidX Room | Apache-2.0 | Existing stores use explicit SQLite access and migration/test logic. Room is an ORM, not encryption or authority. | Defer with encrypted-storage migration. Do not convert the outbox in isolation. |
| SQLCipher for Android | Upstream artifact-specific licensing, ABI, notices and key-management terms require verification | Could address encrypted-at-rest SQLite, but requires Android Keystore lifecycle, migration of existing stores, backup/WAL behavior and recovery design. | Future storage-security proof gate, tracked by #518. No package added. |

### 3.2 TLS, identity and policy

| Candidate | License / upstream status | Fit against current code | Decision |
|---|---|---|---|
| OkHttp CertificatePinner | Apache-2.0 | Provides a maintained SPKI pinning mechanism. Current Android uses HttpsURLConnection with a leaf-certificate fingerprint. Required authenticated current/backup SPKI values, canonical hostname and provenance are not available in the repository. | Blocked for 041 runtime until the exact pin material and hostname are Owner-authenticated and source-validation path is approved. Do not invent pins. |
| py_webauthn | BSD-3-Clause | Provides WebAuthn ceremony verification, but does not decide which GLAFIRA action requires step-up, freshness, TTL, binding, replay/consumption or critical-grant classification. | Defer until generic step-up Owner acceptance. A library may implement an accepted factor; it cannot select policy. |
| PyCasbin | Apache-2.0 | Supports RBAC/ABAC policy evaluation. GLAFIRA's current checks bind Owner, Device, Session, Permission, operation and policy revision at protected commit. A generic subject/object/action adapter is not proven to preserve this contract. | Do not replace current authorization. Consider a non-authoritative policy-matrix test harness later, if it reduces duplicated policy tests. |
| Open Policy Agent | Apache-2.0 | Adds a separate policy engine/process and policy distribution/availability boundary. No measured need for a second policy authority exists. | Defer / not selected. No sidecar or remote policy call in 041. |

### 3.3 Audit, notifications and observability

| Candidate | License / upstream status | Fit against current code | Decision |
|---|---|---|---|
| sqloutbox | MIT; PyPI release 2026-06-13, upstream describes beta | SQLite-based, but its consumer executes SQL against remote databases, delivery is at-least-once, idempotency requires explicit sequence injection, one drain per database directory, and it has no TTL/expiry or priority. It is not a drop-in replacement for the GLAFIRA NotificationOutbox or Android operation outbox. | Reject for current 041 runtime. It solves a different transport/SQL replication problem. |
| OpenTelemetry | Apache-2.0 | Traces/metrics are useful operational diagnostics but are not the immutable/security Audit Journal. Exporters can create data-egress and secret-redaction risks; current task boundary says external egress denied. | Defer. Future local-only, opt-in diagnostics with explicit redaction, bounded retention and export consent; never replace Audit. |
| CloudEvents | Apache-2.0 | Standard event envelope, not durable delivery, idempotency, ordering or authorization. Existing contracts have domain-specific event allowlists. | Record as interop option only. No event schema migration in 041. |
| Tauri notification plugin | Official Tauri plugin; verify exact crate/npm license and version at adoption | Displays native OS notifications. It does not provide server-side notification obligations, trusted-device recipient snapshots, delivery receipts or ACK semantics. | Defer until Desktop has an accepted notification-consumer UI path. Do not confuse display plugin with NotificationOutbox. |

### 3.4 Tauri Desktop plugins

Official catalogue: Tauri plugins workspace and release matrix.

| Plugin | Capability | Decision |
|---|---|---|
| Updater | Signed update download/install | Already integrated at 2.13.3; retain owner-confirmation and recovery gates. |
| Stronghold | Encrypted local secret store | Not added: current Windows path uses DPAPI-protected secret material and zeroizing Rust buffers. Stronghold would duplicate the current platform boundary without a demonstrated migration requirement. Revisit for a cross-platform credential store only after a key lifecycle and threat-model review. |
| SQL | Renderer-facing database access | Reject for the application boundary. WebView must not gain direct database access or bypass Core API/Mother Core authorization. |
| Store | Persistent key/value settings | Defer until a concrete setting needs it. Do not move identity/session/security state out of Core authority into renderer storage. |
| Notification | Native OS display | Defer until accepted Desktop notification consumption semantics exist. |
| WebSocket | Client transport | Defer until an accepted streaming/push contract requires it; current authenticated Bridge API does not justify an additional transport. |
| Single-instance | Process singleton | Existing Rust lifecycle/identity lock is more specific than a generic process singleton. Do not replace without proving equivalent owner/session lifecycle behavior. |
| Shell / process | Launch external programs or processes | No broad permission. Existing CoreSupervisor uses narrow native process management; retain least privilege. |
| Logging | Local logs | Not a substitute for Audit. Consider only after redaction and retention rules are accepted. |

## 4. What can be integrated immediately

No new third-party runtime dependency is approved by this review. This is a deliberate compatibility/security decision, not a recommendation to keep writing replacements. The current Stage 1 implementations already use native platform APIs or maintained libraries where they fit. The remaining candidates either duplicate working native APIs, lack required Owner inputs, add a new authority/egress boundary, or do not implement the GLAFIRA delivery contract.

Immediate reuse work is therefore:
1. Keep the existing Tauri updater, AndroidX/Compose, ZXing, FastAPI/Pydantic, Argon2, cryptography and llama.cpp adapter; avoid duplicate dependencies.
2. Keep Android JobScheduler until a measured requirement proves WorkManager materially better.
3. Keep GLAFIRA outbox semantics and add no generic sync/outbox library that changes delivery guarantees.
4. Use OkHttp only after authenticated pin/hostname inputs are resolved.
5. Use WebAuthn only after the Owner selects the factor and per-action step-up contract.
6. Preserve the existing no-external-egress boundary; no telemetry exporter is enabled.

This register is the implementation decision record for the current candidate search. It does not close the associated 041 OQs.

## 5. Next-stage component backlog (not started)

| Stage / gate | Candidate | Entry condition | Intended proof |
|---|---|---|---|
| 041 — after Owner pin material | OkHttp CertificatePinner | Authenticated current/backup SPKI pins, canonical hostname, provenance and permitted source-validation path | Android TLS tests for hostname, chain, current/backup pin rollover and rejection cases; no pin copied from untrusted runtime. |
| 041 — after generic step-up acceptance | py_webauthn | Owner accepts WebAuthn as a factor and defines action tier, freshness, TTL, binding, replay and critical-permission scope | Ceremony verification, single-use challenge, origin/RP binding, replay and credential lifecycle tests; adapter to current Owner session, no replacement IAM. |
| 041 — storage decision | SQLCipher + optional Room | Owner accepts live at-rest encryption design and key lifecycle | Exact artifact license/ABI audit, Android Keystore, migration, backup/WAL, crash recovery and performance proof. |
| Stage 1 measured need | WorkManager | Evidence that JobScheduler cannot satisfy an accepted scheduling requirement | Side-by-side scheduler contract tests preserving owner/device binding, logout/revocation cancellation and durable retry semantics. |
| Stage 1 interop need | CloudEvents | A concrete external interoperability requirement | Versioned envelope adapter preserving existing event types, correlation, redaction, idempotency and auth. |
| Stage 2 observability | OpenTelemetry | Owner-approved local diagnostics/export policy and privacy model | Local-only default, explicit export opt-in, redaction tests, bounded storage, no secrets/prompts/content. |
| Stage 2 policy testing | PyCasbin | Demonstrated need to share policy matrix across services | Non-authoritative test adapter; compare all decisions against GLAFIRA policy contract. No runtime authority. |
| Stage 2 cross-platform secrets | Tauri Stronghold | Desktop becomes cross-platform and DPAPI-only storage is insufficient | Threat-model review, migration/backup/key-rotation proof and least-privilege plugin permissions. |
| Stage 2 notification UX | Tauri notification plugin | Accepted Desktop notification consumer and server delivery/ACK contract | Device-bound event receipt, owner-visible opt-in, generic message content, ACK only after accepted UI interaction if contract requires. |
| Stage 2 streaming | Tauri WebSocket plugin | Accepted server push/streaming contract | Authenticated channel, reconnect/resume, sequence/idempotency and revocation tests. |
| Stage 2 identity federation | External IAM / OIDC | Explicit decision to federate identity; not assumed | Security architecture, authority ownership, recovery and session mapping. FastID is not selected. |

## 6. Exclusions

- No PostgreSQL, Redis/Valkey, OPA sidecar, generic IAM service, cloud telemetry exporter or new authority.
- No Android or Desktop dependency manifest/lockfile changes.
- No replacement of Core Lite outbox, policy revision checks, Audit Journal, DPAPI handling or JobScheduler.
- No production TLS pin values, step-up policy values or device key-rotation policy inferred from upstream projects.
- 041 remains incomplete; 047 and 042 remain paused.


## 3.5 Additional audit-library candidates checked

The search also surfaced several small append-only/hash-chained Python audit packages. None is approved as a replacement for GLAFIRA AuditJournal.

| Candidate | Observed design | Why it is not a drop-in |
|---|---|---|
| [firm-audit](https://pypi.org/project/firm-audit/) | Append-only records, SQLite/PostgreSQL/MySQL support, optional HMAC seals and verification | Need to prove it can append through the caller-owned GLAFIRA transaction, enforce the accepted event allowlist/redaction, and preserve Owner-only read/export/legal-hold semantics. A second DB connection or implicit schema would break atomicity. |
| [rust-py-audit](https://pypi.org/project/rust-py-audit/) | JSONL hash chain, optional fsync, FastAPI middleware and optional remote flush | Free-form metadata and a separate file append do not join the same SQLite transaction as an identity transition. Middleware request logging is not the accepted Audit event catalogue. |
| [audittrail](https://pypi.org/project/audittrail/) | FastAPI middleware, SQLite backend and optional encrypted request/response bodies | Request/response capture conflicts with GLAFIRA's strict prohibition on secrets and owner payload capture. No same-transaction domain-event adapter is established. |
| [Tamperlog](https://pypi.org/project/tamperloom/) / [tamperlog](https://pypi.org/project/tamperlog/) | Append-only JSONL / hash-chain or Merkle checkpoint concepts | Integrity evidence needs a separately protected checkpoint/anchor to detect truncation. These do not implement GLAFIRA's event schema, authorization, retention, legal holds or transaction boundary. |

Decision: keep the current domain AuditJournal and tests. Hash-chain/Merkle techniques may inform a future integrity-proof design, but no library is inserted into the identity transaction until a proof shows it can use the same transaction/connection and the Owner has accepted the event/retention/access policy.

## 3.6 Exact WebAuthn compatibility caveat

The current Duo Labs py_webauthn project declares BSD-3-Clause and its current pyproject requires cryptography >=49.0.0 and pyOpenSSL >=26.3.0. GLAFIRA Mother Core currently pins cryptography 46.0.5 and does not declare pyOpenSSL. Therefore the current upstream cannot be added as a harmless optional dependency without changing the existing cryptography dependency graph and re-running license, lock, compatibility and security checks. This is an additional reason to defer it until the Owner accepts a WebAuthn factor for generic step-up.

The separate fastapi-passkeys project is still Alpha (0.2.x) and its documented SQLAlchemy/Redis adapters do not match the current Core Lite boundary. It is a research lead, not a production dependency.


## 3.7 Additional Android sync candidates and actual adoption blockers

- [Outsync](https://github.com/imad213dev/outsync) is Apache-2.0 and describes a persistent SQLite outbox, ordered push, conflict handling and WorkManager scheduling. It is currently 0.1.0, with Maven Central publishing and several adapters still on its roadmap. Its entity-level coalescing and client/server version conflict model are not equivalent to GLAFIRA's immutable operation identity, idempotency fingerprint, receipt lookup and no-replay-after-uncertain-commit rules. Keep as a future test candidate only.
- [Sync-Engine-Library](https://github.com/Prathamesh2640/Sync-Engine-Library) is Apache-2.0 and publishes modular Android AARs. Its documented Kotlin 2.2.x / AGP 9.2.x baseline differs from GLAFIRA's Kotlin 2.0.21 / AGP 8.7.3 baseline. The project reports AGP 8.x consumer support, but transitive Kotlin/compiler compatibility and lock/verification integration would still need a proof. Do not add it as a shortcut.
- Android's official offline-first guidance explicitly describes Room-backed durable queues and WorkManager retries. This is a useful reference architecture, not a requirement to replace a working native JobScheduler implementation. The current scheduler already persists a unique network-constrained job and uses exponential backoff; it also revalidates Owner/Device binding and cancellation at the domain boundary.

## 3.8 Tauri plugin installation blockers discovered

Two repository-level constraints make a casual plugin installation unsafe today:

1. The current Desktop Rust manifest declares rust-version 1.92, while the current official Tauri plugin support table reports Rust 1.94 for its plugin set. Exact crate releases must be checked individually; the latest catalogue cannot be assumed compatible with the pinned Desktop toolchain.
2. Both apps/mother-desktop/package-lock.json and apps/mother-desktop/src-tauri/Cargo.lock are absent from main. Issue #632 records the missing outputs; #668 documents the trusted promotion artifact and a PR Gate deferred-output deadlock. The reviewed artifact is not yet promoted. Dependency governance requires exact pins, lockfiles, provenance/license evidence and SBOM before a new plugin can be accepted.

Therefore, no new Tauri plugin should be added to Desktop until the existing trusted lockfile-promotion path is repaired. This is not a reason to stop evaluating plugins; it is the prerequisite that prevents an unrepeatable or unreviewable dependency graph. The existing updater remains integrated and pinned separately.

## 3.9 Additional audit integrity leads

- [firm-audit](https://pypi.org/project/firm-audit/) advertises append-only SQLite/PostgreSQL/MySQL records and optional HMAC/range seals. It is worth an API-level proof later, but no evidence yet shows it can append through the caller-owned transaction and preserve GLAFIRA's allowlist, redaction, legal-hold and Owner-only access semantics.
- [Viprasol audit-log](https://github.com/Viprasol-Tech/audit-log) is MIT and demonstrates hash-chained entries, but its described durable SQLite backend is still on the roadmap. It is not a durable AuditJournal replacement today.
- [audittrail](https://pypi.org/project/audittrail/) and [rust-py-audit](https://pypi.org/project/rust-py-audit/) use request middleware or separate JSONL/file persistence. Request/response capture and free-form metadata are not acceptable substitutes for the approved domain-event allowlist and same-transaction append.
- [Tamperlog](https://pypi.org/project/tamperlog/) describes RFC 6962-style Merkle checkpoints. This may inform future external checkpoint proofs, but a checkpoint authority/anchoring policy is not selected. Do not add it to the current Audit write path.

These are research leads only. No candidate is represented as production-ready merely because it advertises tamper-evidence.


## 3.11 Android Chat E2EE — Google Tink 1.24.0

**Candidate only; not integrated.** Tink Java 1.24.0 (Apache-2.0) exposes the exact HPKE Base suite required by ADR-0026: X25519/HKDF-SHA256/AES-128-GCM, including NO_PREFIX output, and provides AES-256-GCM, Tink protobuf keyset serialization and explicit AndroidKeystore AEAD APIs. The current Android minSdk 26 is compatible with Tink's Android API 24+ requirement.

The Owner-selected Python HPKE provider in GLF-BLK-032 is pyhpke; Tink would be the Android-side provider, not a replacement for that decision. Before integration, the project still needs a cross-language RFC 9180 vector, a canonical byte encoding for message AAD and HPKE info, and the exact Gradle dependency/verification/license/SBOM update. Do not use AndroidKeysetManager's opportunistic cleartext fallback. Detailed packet: [Android Chat E2EE Tink decision packet](../dependencies/ANDROID_CHAT_E2EE_TINK_DECISION_PACKET_2026-12-17.md).
