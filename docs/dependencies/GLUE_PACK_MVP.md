# GLAFIRA MVP Glue Pack and Deferred Component Register

**Status:** architecture-aligned candidate register; not a dependency approval or implementation claim.  
**Reviewed against:** ADR-0001–0008 and the Stage 1 topology supersession sections in ADR-0005/0006/0007 (2026-12-05). This register is a candidate inventory, not a claim that any profile or dependency is implemented.  
**Purpose:** consolidate the supplied `GLUE_PACK_MVP.md` and the earlier specialized-library shortlist into one maintained register.

> A component appearing here does not mean it is installed, selected, shipped, or implemented. Normative stack decisions remain in ADRs. The Implementation Register remains the authority for executable product status. Exact versions and resolved licenses belong in `dependency-ledger.csv` only after a component is actually selected and added.
>
> **Stage 1 topology:** Android and Server Desktop are authenticated clients. The server-hosted Mother Core is the sole authoritative runtime. The local Mother and Mother LAN profiles described in older sections below are historical/future candidates only; they are not Stage 1 deployment profiles, required deliverables or authority fallbacks. No local Core sidecar is bundled or supervised by Server Desktop.

## 1. Non-negotiable integration rules

1. Every component sits behind a GLAFIRA-owned interface/adapter where replacement is realistic. Domain contracts must not expose vendor-specific types.
2. No speculative dependency batches. Add only what the next working feature requires.
3. Before adoption, record exact upstream URL, immutable version/revision, direct and transitive licenses, target platforms/ABIs, maintenance/security evidence, resource cost, lockfile/checksum, SBOM impact, tests and exit path.
4. Model weights, native binaries, fonts, icons and other assets have separate provenance and licensing records.
5. A library is not a product feature. Status progresses through: `tracked` → `evaluated` → `selected` → `integrated` → `verified`. Only the final state may support an implementation claim.
6. Revisit deferred items automatically at the relevant stage gate. Re-evaluation does not auto-install or waive license, security, compatibility, performance or owner-approval requirements.
7. Stage 1 does not require a local Mother or Mother LAN runtime. The server-hosted Mother profile is authoritative; local client storage is limited to explicitly permitted cache, drafts and outbox. A future local-only profile requires a new owner-approved architecture decision and must not alter Stage 1 authority.
8. Never let model output authorize actions, construct arbitrary shell commands, or bypass typed permissions and confirmation gates.

## 2. Architecture boundaries that control this register

### Explicit dependency profiles

| Profile | Stage 1 disposition | Components / boundary |
|---|---|---|
| Android Client | **Stage 1 client** | Kotlin/Compose, one HTTP/WebSocket client, kotlinx.serialization, Room/SQLite only for permitted client-local cache/drafts/outbox, Android Keystore; WorkManager only for deferrable platform work. No Python, PostgreSQL, Redis/arq, Docker or server credentials. |
| Server Desktop Client | **Stage 1 client** | Tauri 2 + Rust shell and approved UI stack; authenticated remote API/Bridge client and server-administration UI. No bundled or supervised Mother Core sidecar and no authoritative local task database. |
| Server-hosted Mother Runtime | **Stage 1 authoritative runtime** | FastAPI/Pydantic, PostgreSQL + SQLAlchemy/Alembic/asyncpg, Ollama model runtime, isolated bot/workspace execution; Redis/Valkey only if selected for transient coordination. |
| Mother Local / Mother LAN | **Historical / deferred future candidates; not Stage 1** | Older local Core, SQLite task authority and LAN profiles are not required or enabled by the current topology. Reconsider only through a new owner-approved ADR. |

Server and client dependency manifests/lockfiles must be separate. Do not share one requirements.txt, Python environment, container image or dependency graph between server runtime, Android and Server Desktop. Maintain separate SBOM and license-scan outputs for the server image, Android APK, Server Desktop bundle/Node and bot images; one aggregate SBOM is not a substitute for profile-level review. CI must reject server Python packages in Android/client packaging and reject client-only dependencies in the server image. Deferred local-only profiles are excluded from Stage 1 gates until separately approved; an absent runtime profile is reported as not yet present, never as validated.

| Boundary | Normative baseline | Consequence for dependencies |
|---|---|---|
| Android | Native Kotlin; Compose presentation; Python is not packaged on Android; llama.cpp is the selected local inference runtime | Python/Flutter Android wrappers are excluded. Android libraries must support the actual Android ABI/API range and device budget |
| Server Desktop | Tauri 2 + Rust client shell; authenticated remote API/Bridge; no Python Core sidecar or authoritative local Mother database | Tauri capabilities are least-privilege; server-side Python packages and process supervision belong only to the server runtime |
| Stage 1 Core deployment | One server-hosted Mother Core profile | PostgreSQL is authoritative for durable domain/task state; Redis is optional transient coordination only |
| Deferred local-only profiles | Historical/future candidates only; not part of Stage 1 | Do not add local Core/LocalTaskQueue requirements to Android or Server Desktop; reopening requires a separate owner-approved ADR |
| Bridge | Versioned authenticated contracts; REST + WebSocket for the current Android/Mother pair; SSE where one-way streaming is sufficient | Synchronization libraries must be proven compatible with Bridge authority, reconnect, idempotency and deletion semantics |
| Memory | PostgreSQL server-authoritative owner memory with three approved memory levels; SQLite only for explicitly permitted client-local cache/drafts/outbox | Retrieval libraries remain replaceable adapters and never become the source of truth |
| Sync | No bespoke CRDT for MVP; use a maintained implementation only after a proof of compatibility | Do not merge security/economic records through generic CRDT/LWW |
| Backup | Local protected destination first; encrypted copies; Yandex Disk first and Google Drive next where cloud backup is explicitly enabled | Backup and synchronization remain separate systems |

## 3. Contracts and validation

| Component | Disposition | Integration notes |
|---|---|---|
| FastAPI + Pydantic v2 | **Accepted baseline** | FastAPI is the Core API framework; Pydantic models define validated boundary objects |
| RFC 9457 Problem Details | **Adopt as contract pattern** | Define one Pydantic error envelope; no third-party runtime package |
| CloudEvents (restricted profile) | **Adopt only where useful** | Define a small versioned event envelope; do not implement the full CloudEvents ecosystem without a use case |
| UUIDv7 | **Preferred identifier format** | Use RFC 9562 UUIDv7 consistently across Python/Kotlin/Rust/TypeScript where supported. Avoid introducing ULID as a second canonical ID format |
| `ulid-py` / ULID | **Not selected** | Do not mix ULID and UUIDv7 without a concrete interoperability requirement |
| Schemathesis | **MVP — mandatory API CI gate when a runnable Core API exists** | Run generated requests against the actual FastAPI ASGI app. Until the app/entrypoint exists, CI must report this integration as explicitly pending; never test a fake API and call it a product test |
| `oasdiff` | **MVP — mandatory CI gate now** | Validate OpenAPI and fail on breaking changes against the base branch in .github/workflows/contracts.yml |
| `openapi-typescript` | **MVP — mandatory generation check** | Generate types in CI from the canonical OpenAPI file; this is a reproducibility check, not a claim that the Tauri frontend is implemented |
| Zod | **Conditional** | Frontend validation only; server-side Pydantic and canonical schemas remain authoritative |

The current contracts/v1/openapi.yaml is provisional and its README says a complete executable compatibility harness is not yet present. Contract CI policy: Spectral (or an explicitly approved equivalent) lints OpenAPI; oasdiff checks breaking changes; JSON Schema validates task/result/event/webhook payload schemas; TypeScript generation is required now. Kotlin and Rust client generation/check-only jobs become required before those clients consume a changed contract; select and pin the generators in a dedicated toolchain decision rather than silently introducing unreviewed generators. Compatibility smoke tests for previous client versions become required once released clients exist. .github/workflows/contracts.yml is the mandatory contract CI entry point: oasdiff validates the schema and detects breaking changes now; TypeScript generation runs as a reproducibility check; Schemathesis property/API tests become a blocking runtime gate once the real FastAPI ASGI app can launch in CI. Until then, Schemathesis is explicitly pending/skipped—not passed. Never claim live API fuzzing before it runs against the implementation.

## 4. Reliability, lifecycle and task state

| Component | Disposition | Integration notes |
|---|---|---|
| `tenacity` | **MVP candidate** | Bounded retry/backoff for transient provider/network failures only. Side effects require idempotency keys and outcome reconciliation; never blindly retry writes |
| `python-statemachine` | **Conditional candidate** | A Python implementation may help Core, but the canonical task states/transitions must remain language-neutral and persisted. Do not make a Python package the cross-client contract |
| `slowapi` | **Server-profile candidate** | Rate limiting is useful at authenticated API boundaries. Proxy headers and client identity must be trusted/configured explicitly |
| `filelock` | **Narrow utility only** | May coordinate a backup/restore operation against another process. It is not a replacement for SQLite transactions, WAL or SQLite's own locking |
| `arq` | **Not selected** | Redis is already approved only for ephemeral cache/short-lived coordination. The arq upstream describes itself as maintenance-only; do not make it the new durable workflow engine |
| `forktex-flow` | **Rejected for core** | AGPL-3.0 conflicts with the project's no-AGPL-in-core policy; a commercial license is not part of the free-first MVP |
| `odysseys-py` | **Unverified candidate; defer** | Exact upstream, release history, license, recovery semantics and local SQLite support must be established before reconsideration |
| PostgreSQL-backed workflow engines | **No separate workflow-engine dependency selected for MVP** | Server task state remains authoritative in PostgreSQL behind the GLAFIRA-owned TaskQueue contract; any workflow engine must be evaluated as an adapter and cannot replace Core authorization or task lifecycle |

Durable Stage 1 task state belongs in server PostgreSQL. Redis may accelerate transient coordination but cannot be the only copy of a task, checkpoint, attempt or result. Review the exact selected Redis/Valkey version's license and distribution model before use; Valkey is an alternative to evaluate, not an automatic selection. A separately deployed broker/service does not eliminate network, operational or license obligations. The Core exposes a vendor-neutral TaskQueue contract whose Stage 1 adapter must persist durable task state in PostgreSQL; any Redis adapter is transient dispatch/coordination only. LocalTaskQueue and SQLite-persisted Mother Local jobs are deferred with the unapproved local-only profile. See Task Queue Contract.

## 5. Observability and notifications

| Component | Disposition | Integration notes |
|---|---|---|
| `structlog` | **Python-sidecar candidate** | Structured logs only. Enforce allow-listed fields, redaction in the logging pipeline, retention classes and encrypted-at-rest storage |
| Healthchecks | **Optional server-operations integration candidate; self-hosted/owner-controlled** | Backup/cron freshness notifications only; not a Mother runtime dependency. Core health/readiness and recovery behavior must work without this external notification service |
| `ntfy` | **MVP optional notification adapter; off by default** | Self-host or use an explicitly approved endpoint; minimal metadata only. Network delivery requires owner opt-in, authentication and exact server/client license review |
| Alertmanager | **v0.2 candidate** | Consider only when Prometheus-style alert routing is needed; keep alert payloads metadata-only and profile-isolated |
| OpenTelemetry SDK | **Optional instrumentation candidate** | SDK-only instrumentation may be evaluated without requiring a hosted backend; exporter endpoints and telemetry disclosure remain explicit opt-ins |
| Loki / Tempo / Promtail | **Not in MVP/default supply chain** | Review each exact component/version/license independently; do not assume the Grafana stack shares one license or bundle policy |
| Prometheus | **v0.2 candidate** | Apache-2.0; add only when measured metrics and operational dashboards are needed |
| VictoriaMetrics | **v0.2 alternative candidate** | Apache-2.0; evaluate if a self-hosted metrics store is needed without bundling Grafana |
| Grafana OSS | **Excluded from core/default distribution** | AGPL-3.0. If ever used, it must remain a separately deployed observability contour and must not be bundled or linked into core without an explicit license-policy change |
| `neural_tts` | **Deferred** | Voice is outside the current MVP. Revisit only with an explicit voice-stage gate, model/license review and Android resource measurements |

Log redaction is not satisfied by adding structlog. The implementation must test that passwords, API/session tokens, VPN keys, private keys, sensitive PII and message contents do not enter ordinary logs. Metadata-first tool logging and temporary, visible debug capture follow ADR-0008.

## 6. Security, cryptography and supply chain

| Component | Disposition | Integration notes |
|---|---|---|
| `argon2-cffi` | **Server-auth candidate** | Use for password verifiers only if the Core owns password authentication. It is not a replacement for OS/device authentication or Android Keystore |
| Python `cryptography` | **Targeted candidate** | Use only for a defined envelope/key-wrapping or protocol operation not already provided by platform APIs or the selected backup/database engine |
| SQLCipher | **MVP release gate / evaluation candidate** | Verify exact artifact, license/notices, Room integration, native ABI coverage, key lifecycle, migration and performance on Realme 8i before claiming encrypted Room or releasing production data storage |
| Android Keystore | **Accepted platform mechanism** | Device-bound key storage; do not substitute a generic Python keyring or deprecated AndroidX wrapper |
| AndroidX Security Crypto | **Do not add for new code** | AndroidX Security Crypto 1.1.0 deprecated all APIs in favor of platform APIs and direct Android Keystore use |
| `age` | **Optional portable-archive candidate** | Do not add another encryption layer over restic by default. Consider only for a separately specified portable encrypted export |
| `restic` | **MVP backup-engine candidate** | Restic already encrypts repository data and authenticates stored content. Verify Windows/Linux packaging, restore drills, key recovery and repository compatibility |
| `minisign` | **Not needed for Tauri updater by default** | Tauri updater already has its own Ed25519 signing flow. Add minisign only if a separate artifact-signing use case is defined |
| `python-keyring` | **Not the default secret abstraction** | Prefer explicit OS-backed adapters: Windows Credential Manager/DPAPI, Android Keystore, macOS Keychain, Linux Secret Service/KWallet |
| `gitleaks` | **MVP CI candidate** | Secret scanning; must not replace runtime secret handling or redaction tests |
| Trivy | **MVP CI candidate** | Scan images, filesystems and dependencies where relevant; pin the scanner and database policy, and distinguish findings from legal license review |

The SQLCipher for Android upstream documents Room integration and Android ABI support, but the native library must be explicitly loaded. This is a feasible route, not proof that the current Android shell already uses an encrypted Room database. Do not store the database passphrase beside the database or in ordinary preferences.

## 7. Data stores and local search

Client and server dependency graphs are separate. Android and Server Desktop may use SQLite-family storage only for explicitly permitted client-local data. PostgreSQL drivers, SQLAlchemy, Alembic, Redis and server task adapters belong only to the server-hosted Mother runtime and must not be packaged in Android or the Server Desktop client.

| Component | Disposition | Integration notes |
|---|---|---|
| SQLite | **Client-local storage only, where explicitly permitted** | Android and Server Desktop may store approved cache, drafts and outbox data; no local Mother database, authoritative memory or independent domain authority is permitted in Stage 1 |
| Room | **Android MVP candidate** | Use ordinary Room for development/smoke builds until the exact SQLCipher pairing is proven. Migration and transaction tests required |
| SQLCipher + Room | **Unverified; release-blocking security gate** | Verify exact Room version and SQLCipher Android artifact, native ABI, key lifecycle, existing-DB migration, WAL/backup coverage, startup and CRUD performance on Realme 8i. Until proven, ordinary Room plus field-level AES-GCM using Android Keystore is a development fallback only; it does not satisfy ADR-0007 full-database-encryption requirements and is not release-ready |
| SQLite FTS5 | **Deferred for a measured client-local retrieval need** | Stage 1 server memory retrieval starts with PostgreSQL structured records/full text per ADR-0001; FTS5 may serve only explicitly permitted client-local cached data |
| `sqlite-vec` | **Deferred; client-local use only if separately justified** | Verify Kotlin/Rust bindings, extension loading, Android ABI and SQLCipher compatibility plus memory/latency; it must not replace PostgreSQL server memory or introduce a second authoritative store |
| `aiosqlite` | **Deferred; not a Stage 1 dependency** | Reconsider only for an explicitly approved future local-only profile; it is not the server Mother persistence adapter |
| `rusqlite` | **Conditional client-local Rust adapter** | Use only for a concrete permitted client-local database operation; do not create a second owner for the same client-local database or any local Mother authority |
| SQLAlchemy 2.x + Alembic + asyncpg | **Server runtime baseline candidates** | PostgreSQL ORM, migrations and async driver; server-only, not dependencies of Android or Server Desktop |
| PostgreSQL + pgvector | **PostgreSQL server baseline / vector deferred** | PostgreSQL is the server-profile authoritative store. ADR-0001 explicitly starts with structured records/full text, not a separate vector database; defer pgvector until measured retrieval need |
| Redis | **Server runtime only; optional infrastructure** | Cache, rate limiting, short-lived locks and transient coordination only; never sole durable task storage. Not a client dependency |

Avoid adding both a vector database and a vector extension before the memory retrieval benchmark demonstrates a need. The first memory implementation should preserve the three approved memory classes and a replaceable retrieval interface.

## 8. Synchronization and CRDT candidates

| Component | Disposition | Integration notes |
|---|---|---|
| Tombstones + operation/event log | **Required design pattern** | Deletions must propagate and must not reappear after reconnect; retain domain-specific authority and idempotency |
| `sqliteai/sqlite-sync` | **Candidate for controlled proof of concept** | The upstream repository declares Apache-2.0 and documents an Android package. Still verify self-hosted backend behavior, Bridge compatibility, encryption/SQLCipher interaction, schema evolution, deletion semantics, offline replay and conflict behavior before selection |
| Loro / Automerge / yrs | **v0.2 alternatives** | These are CRDT building blocks, not interchangeable drop-in SQLite replication engines. Compare data model, persistence, bindings and merge semantics against the exact synchronized record classes |
| Bespoke CRDT | **Rejected for MVP** | ADR-0007 explicitly says not to write a custom CRDT for MVP |
| `synclayer` | **Deferred; provenance unresolved** | File synchronization is outside the current structured-record sync scope. Exact upstream/license and self-hosted operation are not yet established |

Only suitable owner data (memory, settings and project context) may use CRDT semantics. Identity, device trust, permissions, entitlements, audit commitments and economic ledger records remain authoritative domain state and must not be merged by generic last-write-wins.

## 9. Backup and cloud transfer

| Component | Disposition | Integration notes |
|---|---|---|
| `restic` | **MVP candidate for Mother/Server backup** | Built-in repository encryption; verify snapshot retention, restore, portability and key recovery. Each backup set also needs a signed manifest, checksums, and a successful clean-environment restore drill |
| `rclone` | **MVP candidate for provider transport** | Use as a replaceable provider adapter for owner-approved cloud destinations; verify Yandex Disk first and Google Drive next, OAuth token storage and restore from a clean host |
| Healthchecks | **Optional, owner-controlled MVP integration** | Backup/cron freshness notifications only; local watchdog and freshness checks remain native and never depend on Healthchecks |
| `age` | **Optional, not layered by default** | Do not double-encrypt restic repositories without a separate export requirement |

Backup is not synchronization. Android client-local export/restore and server-hosted Mother backup have different data owners and require separate explicit manifests. A Mother Local backup is a historical/deferred profile, not a Stage 1 deliverable. A successful upload is not a successful backup; integrity verification and a clean-environment restore drill are required.

## 10. AI runtime, retrieval and evaluation

| Component | Disposition | Integration notes |
|---|---|---|
| Ollama | **Accepted baseline** | Initial local/self-hosted inference server for the Core/Mother profile |
| llama.cpp | **Accepted Android inference baseline** | Native local runtime; keep model loading off the UI startup path and enforce RAM/thermal/battery budgets |
| Instructor | **Optional structured-output adapter** | First use Pydantic schemas and provider adapters. Add Instructor only if it materially reduces integration complexity without hiding provider-specific failure modes |
| FastEmbed | **Deferred** | Embeddings are not required for the first memory/search path; measure FTS retrieval first and review model-weight licenses separately |
| promptfoo | **Development/evaluation candidate** | Use only when a maintained prompt regression suite is needed; no runtime dependency |
| ormah | **Deferred memory-retrieval candidate** | Verify exact upstream, license, persistence format, deletion/export behavior, privacy, and whether its retrieval can remain an adapter over GLAFIRA-owned memory |
| swadb / AgentDB | **Deferred; likely over-scoped for MVP** | Do not replace PostgreSQL server-authoritative memory or create a second canonical owner-memory store. Reconsider only with a measured retrieval gap and migration/backup proof |
| pylolm | **Excluded** | Python Android wrapper conflicts with the native Kotlin Android boundary and selected llama.cpp integration |
| whisper_cpp_flutter_plus | **Excluded for current Android stack** | Flutter bindings do not fit the native Kotlin application; voice is deferred |
| pyxpo-speech | **Excluded for current Android stack** | Python speech wrapper is not an Android production runtime; voice is deferred |
| neural_tts | **Deferred** | No TTS in current MVP; model files require separate license, provenance and resource review |

The Android model is approximately 1.12 GB and the minimum device has 4 GB RAM. Any additional model, embedding runtime or speech model must pass measured peak RAM, startup, thermal, battery and storage gates before it can enter a release.

## 11. Server Desktop UI and Android client libraries

### Server Desktop / Tauri

| Component | Disposition | Integration notes |
|---|---|---|
| Tauri 2 + Rust | **Accepted architecture baseline** | Standalone Windows application with a supervised Python 3.12 Core sidecar |
| `tauri-plugin-updater` | **Accepted direction** | Official updater with Ed25519 signatures, private key in GitHub Actions Secrets, public key in app config, rollback and signed artifacts |
| `tauri-plugin-shell` | **Conditional, least privilege** | Only pre-authorized sidecars invoked through a Rust-owned executable/argument allowlist. No arbitrary shell.open, generic command execution or frontend-controlled Command::new; deny shell capability to the WebView by default. Desktop Node receives no shell capability; production Core lifecycle belongs to a supervisor/service, not a GUI child process alone |
| fs / http / log / store / dialog plugins | **Per-capability evaluation** | Add only required capabilities and restrict filesystem paths, network origins and exposed commands |
| React + TypeScript + Vite | **Pending UI-stack ADR** | Tauri is selected; this frontend stack is not automatically approved by that decision |
| Tailwind, TanStack Query, Zod | **Conditional on React/TypeScript selection** | Do not add before the frontend ADR and actual UI implementation |
| Vitest + Testing Library | **Conditional frontend test stack** | Add with the actual frontend |
| Playwright | **v0.2 / E2E candidate** | Verify Tauri WebView/desktop-driver support and reproducible Windows execution before selecting |

### Android

| Component | Disposition | Integration notes |
|---|---|---|
| Kotlin + Jetpack Compose | **Accepted architecture baseline** | Current smoke shell is still Views-based; Compose remains implementation work |
| OkHttp or Ktor Client | **Choose one after Bridge adapter prototype** | Both are not required. Test WebSocket/SSE needs, TLS configuration, reconnect and dependency footprint |
| kotlinx.serialization | **MVP candidate** | Use generated/typed payloads aligned with canonical contracts |
| Room | **MVP candidate** | Local persistence abstraction; evaluate with SQLCipher if encrypted database is required |
| WorkManager | **MVP candidate** | Deferrable background work only; do not promise exact periodic execution under Android Doze/OEM policies |
| Hilt or Koin | **Not selected** | Choose one only when dependency graph complexity justifies DI; do not add both |
| ZXing + CameraX | **Conditional pairing capability** | Add when QR pairing is implemented; verify camera permission and offline pairing flows |
| AndroidX Biometric + Android Keystore | **Accepted platform direction** | Use AndroidX Biometric for biometric UX where needed; use Android Keystore directly via KeyGenParameterSpec and Cipher for key generation/use. Do not introduce AndroidX Security Crypto as a new abstraction |
| AndroidX Security Crypto | **Excluded for new code** | All APIs deprecated in 1.1.0 in favor of platform APIs and Android Keystore |

## 12. Build, CI and documentation tooling

| Component | Disposition | Integration notes |
|---|---|---|
| Docker / Compose | **Server runtime and development only** | Not a dependency of the Server Desktop client; used only if selected for server deployment/isolation |
| uv | **Python 3.12 packaging candidate** | Isolated, hash-locked environment; system Python is not a runtime dependency |
| GitHub Actions | **Already used** | CI/CD platform, not a distributable dependency |
| pre-commit | **MVP developer-tool candidate** | Pin hooks and versions |
| Dependabot | **MVP repository automation candidate** | Review update PRs; do not auto-merge unverified dependency changes |
| actionlint | **MVP CI candidate** | Workflow static validation |
| hadolint | **Optional CI-only tool** | GPL-3.0; not shipped in product. Use only if Dockerfiles are actually maintained and policy permits CI-only GPL tooling |
| MkDocs Material / Mermaid / MADR | **Documentation candidates** | Add when a published documentation site or diagram generation workflow is required |
| CODEOWNERS / CONTRIBUTING / SECURITY / DCO | **Governance baseline** | DCO workflow exists; the required-status-check branch rule still needs separate GitHub administration |

## 13. First-build dependency priorities

The first builds should add dependencies only along the working vertical slice:

1. **Android shell:** restore reproducible Gradle Wrapper/build; implement Compose UI; add one network client and typed serialization; persist the real local conversation/outbox state; add encrypted storage only after a tested key lifecycle.
2. **Server Desktop:** Tauri 2 + Rust client shell, authenticated remote API/Bridge and administration UI; no Python Core sidecar. The server-hosted Mother runtime is deployed and operated separately.
3. **Bridge:** versioned OpenAPI/JSON Schema contracts, device authentication, idempotency, bounded retries and reconnect tests; then add contract fuzzing/diff checks.
4. **AI:** connect Ollama in the Core profile and llama.cpp behind the Android native adapter; verify actual inference on the target hardware.
5. **Memory:** implement the three approved memory levels in server-authoritative PostgreSQL and begin with structured/full-text retrieval; use SQLite only for permitted client-local cache/drafts/outbox. Benchmark before adding embeddings/vector search or third-party memory frameworks.
6. **Backup:** implement local encrypted snapshot and clean restore; add rclone provider adapters only after local restore passes.
7. **Security/CI:** secret scanning, dependency scanning, license/provenance checks, redaction tests, signed updater and least-privilege Tauri capabilities.

This ordering is a dependency plan, not a claim that the listed capabilities already exist.

## 14. Deferred-component reactivation register

The following are not forgotten. Their review is automatically triggered by the relevant stage gate:

| Trigger | Re-evaluate |
|---|---|
| Memory retrieval quality/latency gate fails | ormah, AgentDB/swadb, FastEmbed, sqlite-vec; compare against FTS and GLAFIRA-owned memory contracts |
| Voice stage is explicitly opened | whisper.cpp native Kotlin integration, offline STT/VAD, neural_tts; do not revive Flutter/Python wrappers without an architecture change |
| Structured file synchronization is approved | synclayer or another self-hosted content-addressed file transport; requires separate file/attachment contract |
| Client-local sync proof of concept begins | sqlite-sync, Loro, Automerge, yrs; validate client-local SQLCipher compatibility, authenticated Bridge behavior, server authority, tombstones and schema migration. These candidates do not create a local Mother or replace the Stage 1 operation-log contract |
| Server-side durable workflow need is demonstrated | evaluate maintained workflow engines against persisted task state, local-mode autonomy, retry/idempotency and license policy; do not default to arq or AGPL |
| Operational metrics justify dashboards | Prometheus first; Grafana only if its AGPL license policy is explicitly changed or a compatible alternative is chosen |
| Remote notification requirement is approved | ntfy or another provider; explicit opt-in, data minimization, authentication and self-hosting review |
| Windows packaging/release work begins | updater, sidecar packaging, signing, rollback, SBOM, runtime lock and Tauri capability audit |

At each stage transition, the project owner/GLAFIRA workflow reviews the matching deferred rows and records one of: `re-evaluate`, `select`, `keep deferred`, or `reject`, with evidence. No owner memory or manual recollection is required.

## 15. Explicit exclusions and non-decisions

- No Python runtime or Flutter speech stack inside Android.
- No AGPL component in the core/default distribution under the current license policy.
- No Grafana OSS in the default stack.
- No forktex-flow in core.
- No new broker or durable workflow service just because it appears in a candidate list.
- No Stage 1 Mother Local or Mother LAN profile. PostgreSQL remains authoritative for server task state; Redis/Valkey is optional transient coordination only.
- No single shared SBOM/license scan for all products: generate separate reports for each actual distributable profile.
- No shell capability for Desktop Node; Mother frontend shell access remains restricted to approved sidecars through Rust.
- No server Python/PostgreSQL/Redis packages in Android or Server Desktop client dependency manifests.
- No production release using plain Room plus field-level encryption as a substitute for ADR-0007 full local database encryption.
- No separate vector database or graph database for MVP.
- No second memory system that owns or duplicates the canonical owner memory.
- No automatic addition of React/Tailwind, Hilt/Koin, OkHttp/Ktor, or multiple CRDT engines.
- No automatic cloud backup, push notification or remote access without explicit owner opt-in.
- No new dependency is added to the Android or Python lockfiles by this document.

## 16. Evidence links reviewed

- [ADR-0001: MVP stack and model baseline](../architecture/adr/0001-mvp-stack-and-models.md)
- [ADR-0002: Python backend and Kotlin Android boundary](../architecture/adr/0002-python-backend-kotlin-android-client.md)
- [ADR-0005: Android/Mother Desktop synchronization policy](../architecture/adr/0005-android-mother-desktop-sync-policy.md)
- [ADR-0006: Consolidated owner decisions and v1 scope](../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md)
- [ADR-0007: Core, Server, Bridge, security and release](../architecture/adr/0007-core-server-bridge-security-release-decisions.md)
- [ADR-0008: Privacy, backup, remote access and contribution governance](../architecture/adr/0008-privacy-backup-remote-access-and-contribution-governance.md)
- [Dependency management policy](../architecture/DEPENDENCY_MANAGEMENT.md)
- [Implementation register](../IMPLEMENTATION_REGISTER.md)
- [SQLCipher for Android](https://github.com/sqlcipher/sqlcipher-android)
- [SQLCipher Android documentation](https://www.zetetic.net/sqlcipher/documentation/)
- [Tauri shell plugin security](https://v2.tauri.app/reference/javascript/shell/)
- [Tauri sidecar permissions](https://v2.tauri.app/develop/sidecar/)
- [AndroidX Security Crypto release notes](https://developer.android.com/jetpack/androidx/releases/security)
- [UUIDv7 — RFC 9562](https://www.rfc-editor.org/rfc/rfc9562)
- [sqliteai/sqlite-sync](https://github.com/sqliteai/sqlite-sync)
- [python-arq/arq](https://github.com/python-arq/arq)
- [Grafana licensing](https://grafana.com/licensing/)
- [restic encryption design](https://github.com/restic/restic/blob/master/doc/design.rst)
