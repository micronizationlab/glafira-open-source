# GLAFIRA Stage 1 Component Register

**Status:** evidence-backed implementation register, not a proposal to add every listed component.
**Reviewed:** 2026-12-13 against ADR-0010–ADR-0016, `PRODUCT_TOPOLOGY.md`, current manifests and source call sites.

## 1. Stage 1 topology

Stage 1 is a **local Windows integration build**. It does not require rented infrastructure, a separate server, PostgreSQL, Redis, Docker, Ollama or an LLM.

- **Mother Desktop (Windows):** Tauri 2 + Rust native shell + React/TypeScript UI. It supervises Core Lite and owns narrow native commands.
- **Core Lite (same Windows computer):** Python 3.12 + FastAPI + SQLite. It is the sole Stage 1 authority for shared data, task state, policy and accepted operations.
- **Android:** authenticated Kotlin client. It owns only explicitly device-local data and a bounded durable outbox. It never accesses Core Lite's SQLite file.
- **Bridge:** authenticated transport boundary. Core Lite remains loopback-only until the separate pairing, TLS/pinning, authorization and LAN-exposure gates are satisfied.
- **Stage 2:** full Mother Core with PostgreSQL; Redis/Valkey may be optional transient coordination. This is a migration target, not a Stage 1 dependency.

Controlling evidence: [Product topology](../architecture/PRODUCT_TOPOLOGY.md), [ADR-0010–ADR-0016](../architecture/adr/), [Desktop manifest](../../apps/mother-desktop/package.json), [Core Lite manifest](../../apps/mother-core/pyproject.toml), [Android manifest](../../apps/android/app/build.gradle).

## 2. Status rules

| Status | Meaning |
|---|---|
| **Integrated** | Present in the current manifest and used by a production code path. |
| **Accepted / not integrated** | Owner-accepted architecture direction, but no production dependency or implementation yet. |
| **Candidate / proof gate** | Must pass a named compatibility, security, license or device test before adoption. |
| **Deferred** | Outside Stage 1 or requires a measured need. |
| **Rejected** | Conflicts with a current architecture or license boundary. |

A package appearing in a lockfile, SBOM or ADR is not proof that its runtime integration is complete.

## 3. Integrated Stage 1 building blocks

| Block | Exact current pin / upstream | License evidence | Platform, cost and boundary | Integration / test evidence | Replacement path |
|---|---|---|---|---|---|
| Tauri native shell | Tauri `2.13.0`; CLI `2.13.0`; Rust MSRV `1.92`. [Upstream](https://github.com/tauri-apps/tauri) | MIT OR Apache-2.0 upstream | Windows desktop; native process, filesystem and OS integration. Keep credentials and privileged HTTP in Rust, never the WebView. | In `apps/mother-desktop/src-tauri/Cargo.toml`; Rust tests and Windows native build are CI gates. | Keep the CoreSupervisor interface replaceable; no direct renderer-to-Core HTTP. |
| Desktop UI foundation | React / React DOM `19.3.1`; Vite `8.4.1`; TypeScript `7.0.2`. [React](https://github.com/facebook/react), [Vite](https://github.com/vitejs/vite) | React MIT; Vite MIT; TypeScript Apache-2.0 | Windows WebView UI; low runtime overhead compared with a second embedded service. UI has no direct database or bearer-token authority. | In `apps/mother-desktop/package.json`; typecheck/build scripts are present. Full task/chat UI remains separate work. | React components remain behind the UI/domain command boundary. |
| Core Lite API/runtime | Python `3.12`; FastAPI `0.165.1`; Uvicorn `0.55.0`; `argon2-cffi 25.1.0`; `cryptography 46.0.3`. [FastAPI](https://github.com/fastapi/fastapi), [Uvicorn](https://github.com/encode/uvicorn) | FastAPI MIT; Uvicorn BSD-3-Clause; argon2-cffi MIT; cryptography Apache-2.0/BSD-3-Clause | Windows local process; one Python runtime, no PostgreSQL/Redis service. Owns API authorization and domain rules. | In `apps/mother-core/pyproject.toml`. Latest Windows Core Lite CI run for PR #545: 509 tests passed (4 skipped) and the wheel built. | Keep FastAPI at the transport edge; domain services remain framework-independent. |
| Local persistence | SQLite via Python standard library; logical schema version **21**. [SQLite](https://sqlite.org) | Public domain | Windows Core Lite only; one durable local authority. SQLite WAL and bounded transactions; no second writer in Android or WebView. | In `glafira_core/database.py`; current `SCHEMA_VERSION = 21`; v20→v21 adds durable cooperative-cancellation intent without widening legacy task CHECK constraints. Migration tests run in Core Lite CI. | Stage 2 adapter may move persistence to PostgreSQL without changing domain contracts. |
| Core Lite durable task lifecycle | Existing SQLite `TaskRepository` + owner-only FastAPI task API; no external queue package. | Python standard library SQLite; no added runtime dependency. | Windows Core Lite only; sole durable task authority. Cancellation is cooperative and never force-kills a worker. | Integrated by PR #628: owner request at `POST /owner/v1/task-queue/{task_id}/cancel`; logical `CANCEL_REQUESTED` projection; lease-fenced `cancellation_requested()` signal and `acknowledge_cancellation()`. Ack requires current unexpired lease and no `IN_FLIGHT` / `OUTCOME_UNKNOWN` external effects. | Keep `TaskRepository` authoritative; bounded worker execution loop remains separate work in #502. |
| Core Lite bounded worker runtime | In-process Python worker pool over the existing `TaskRepository`; no new queue, ORM or broker. | Python standard library threads/events; no added runtime dependency. | Local-only; max 4 workers; production registry is empty and the runtime remains `disabled_no_handlers`. Only statically registered task types can be claimed. Handler declarations reject external egress/effect creation; no shell, dynamic plugin loading or payload-as-code. | Implemented in PR #502: lease heartbeat/fencing, cooperative owner cancellation, bounded handler runtime and shutdown drain, retry-by-lease-expiry using repository backoff, checkpoint resume, effect-journal reconciliation hooks, and owner-only `GET /owner/v1/task-workers/status` diagnostics. Tests cover allowlist, duplicate delivery, stale lease, cancellation, retry/checkpoint, effect reconciliation and shutdown. | Keep production registry empty until each task type has its own owner-approved contract and explicit resource boundary. |
| Android platform / language | Android Gradle Plugin `8.7.3`; Kotlin `2.0.21`; compile/target SDK `35`; min SDK `26`. [Kotlin](https://github.com/JetBrains/kotlin) | Kotlin Apache-2.0; AndroidX components Apache-2.0 | Android 8+ device target; native Kotlin, no Python runtime. | In `apps/android/build.gradle` and app manifest. APK build is covered; instrumentation execution remains a separate CI gate (#314). | Keep platform APIs behind Kotlin interfaces. |
| Android UI foundation | Compose BOM `2025.01.01` (Compose UI `1.7.7`); Material 3 `1.3.1`; Navigation Compose `2.8.8`; Activity Compose `1.10.1`; Lifecycle Runtime Compose `2.8.7`. [ADR-0022](../architecture/adr/0022-android-compose-ui-foundation.md), [AndroidX stable releases](https://developer.android.com/jetpack/androidx/versions/stable-channel) | Apache-2.0 | Native Kotlin UI on Android; reuses maintained AndroidX composition, controls, navigation and lifecycle APIs. No second UI runtime or custom navigation framework. | Integrated by merged PR #586: `MainActivity.kt` hosts `setContent { GlafiraApp(...) }`; `ui/GlafiraApp.kt` uses Material 3, Navigation Compose and lifecycle-aware StateFlow collection. `GlafiraComposeNavigationTest.kt` covers navigation. Dependency versions are pinned in `apps/android/gradle/libs.versions.toml`. | Keep screen/domain boundaries in composables and ViewModels. Future chat UI #501 must reuse this shell rather than create a second framework. |
| Pairing QR scanner | JourneyApps ZXing Android Embedded `4.3.0` + AndroidX Activity `1.10.1`. [ZXing upstream](https://github.com/journeyapps/zxing-android-embedded), [AndroidX Activity release](https://developer.android.com/jetpack/androidx/releases/activity) | ZXing MIT; AndroidX Activity Apache-2.0 | Android camera permission and one scan flow; no continuous camera service. Activity Result API is used through `ComponentActivity`; no second camera/barcode stack. | `apps/android/app/build.gradle` pins both components; `MainActivity` uses `ScanContract`; `PairingScanResultTest` covers cancellation, malformed/expired QR and valid payload awaiting explicit owner confirmation. Gradle dependency fingerprints are updated from the CI-generated graph. | Keep scanner behind the pairing activity contract; ZXing remains the scanner implementation. |
| Android outbox scheduling | Android platform `JobScheduler` / `JobService`; no WorkManager dependency. | Android platform API | Deferrable background work only. OEM/Doze policies prevent promising exact periodic execution. | `OutboxSyncScheduler.kt`, `OutboxSyncJobService.kt`; job revalidates owner/device/session before work. | WorkManager may be evaluated only if it materially simplifies lifecycle without weakening existing controls. |
| Local model adapter boundary | Core Lite `LlamaCppRouter` adapter for an owner-installed llama.cpp server. [llama.cpp](https://github.com/ggml-org/llama.cpp) | llama.cpp MIT | Windows-local only; opt-in and disabled unless the owner configures an explicit local model endpoint. URL validation accepts literal `127.0.0.1` only; no external provider egress or cloud fallback. | Integrated by merged PR #588: `glafira_core/model_router.py` validates and calls the loopback endpoint; `model_api.py` exposes owner-authorized controls; Tauri `model_router_settings.rs` / `core_supervisor.rs` and `ModelRouterSettings.tsx` provide settings and safe supervised lifecycle. Core Lite model-router/API tests and Desktop settings tests cover the path. | Preserve the provider-neutral ModelRouter protocol; replace the local server without changing domain callers. |

## 4. Accepted architecture, not yet integrated

| Block | Accepted direction / license | Current gap and next action |
|---|---|---|
| TanStack Query | Accepted Desktop query/cache direction in ADR-0009; MIT. | Not present in `package.json`. Add only with the actual owner-facing data lifecycle/UI that needs it; no package version is approved by the ADR alone. |
| Persistent owner memory | Core Lite-owned, owner-managed memory; storage must respect the accepted authority and recovery boundary. | Not implemented as a persistent shared-memory domain. Define lifecycle and encryption/recovery before implementation; #485 and #487. |
| Signed Desktop updates | Tauri updater plugin `2.13.3` is in Cargo dependencies; [upstream](https://github.com/tauri-apps/plugins-workspace). | Package presence is not a working signed update path. Signing, candidate verification, checkpoint receipt and production transaction wiring remain open; #293 and #303. |
| Desktop task queue | Native owner-only Tauri commands over the Core Lite task API. | Bridge and owner-facing queue view are separate work; #519 and #511. Core task API hardening #516, cooperative cancellation #627 and bounded worker runtime #502 are integrated; production task-handler registry remains empty pending separate contracts. |

## 5. Candidate / release proof gates

| Block | Upstream / license | Why it is not adopted yet | Required proof |
|---|---|---|---|
| SQLCipher Android | [SQLCipher for Android](https://github.com/sqlcipher/sqlcipher-android); exact distribution license/notice must be verified for the selected artifact. | Not in Android manifests. Current private-notes and outbox SQLite files are not database-encrypted. | Pin exact artifact; verify license/notices, native ABI coverage, Keystore key lifecycle, migration from existing plaintext stores, WAL/backup behavior and performance on the target device. #518. |
| Room | [AndroidX Room](https://developer.android.com/jetpack/androidx/releases/room); Apache-2.0. | Not installed; does not itself encrypt a database. | Evaluate only together with the selected encrypted-storage design and migration tests. |
| WorkManager | [AndroidX Work](https://developer.android.com/jetpack/androidx/releases/work); Apache-2.0. | Not installed. Current implementation uses platform JobScheduler. | Compare actual retry/constraint behavior and resource cost; do not promise exact execution times. |
| OpenTelemetry SDK | [OpenTelemetry](https://github.com/open-telemetry/opentelemetry-java); Apache-2.0. | No SDK/exporter integration is established by the current manifests. | Add only privacy-safe, opt-in local diagnostics with explicit export consent and bounded storage. |
| SQL sync / CRDT libraries | sqlite-sync, Loro, Automerge, yrs; verify each upstream license/version independently. | No selection. They must not create a second authority or bypass the Core Lite operation/ACK contract. | Controlled proof only after encryption, deletion, tombstone, schema-evolution and conflict semantics are demonstrated. |
| Vector search | sqlite-vec / pgvector; verify license and platform compatibility per profile. | Not needed for Stage 1 baseline. | Add only after measured retrieval need; Stage 1 starts with structured records and full-text retrieval. |

## 6. Deferred to Stage 2 or a measured need

- **PostgreSQL / SQLAlchemy / Alembic / asyncpg:** Stage 2 full Mother Core persistence, not Stage 1 Core Lite dependencies.
- **Redis / Valkey:** optional Stage 2 transient coordination only; never the only copy of task state, checkpoint or result.
- **Ollama and server model fleets:** Stage 2 server profile. Stage 1 does not require a model or rented GPU.
- **Docker / container orchestration:** server deployment/isolation only; not a Mother Desktop or Android runtime dependency.
- **pgvector, separate vector databases, graph stores and additional workflow engines:** deferred until a measured gap justifies their resource, operational and recovery cost.

## 7. Rejected for core/default distribution

- AGPL-3.0 components such as Grafana OSS and forktex-flow are not accepted into the core/default distribution under the current no-AGPL-in-core policy.
- Python/Flutter Android wrappers are excluded by the native Kotlin Android boundary.
- A second Android or Desktop shared-data authority, generic WebView HTTP proxy, direct renderer access to SQLite, or provider SDKs embedded in domain services are rejected architecture patterns.

## 8. Active workstream map

| Workstream | Current issue / next action |
|---|---|
| Android UI | #496 Compose shell; #501 chat UI after authority/consent decisions in #522. |
| Android storage security | #518 define encrypted-at-rest storage and migration before production data. |
| Android background/pairing | #514 migrate QR flow; #314 execute instrumentation tests on an emulator lane. |
| Core Lite memory | #485 memory v0.1; #487 encryption/recovery boundary. |
| Model Router | Integrated by merged PR #588: owner-authenticated local llama.cpp settings, supervised restart/rollback and explicit loopback health probe. The adapter remains opt-in and provider-neutral; no model is required or enabled by default. |
| Desktop lifecycle | #488 bounded graceful Core Lite shutdown; #539 Core task-executor drain. |
| Backup / recovery | #275 clean-environment restore drill and verified update checkpoint integration. |
| Supply chain | #513 Desktop lockfiles; #527 Android Gradle lockfiles and verification metadata. |

## 9. Supply-chain evidence limits

- Direct dependency pins above are read from current manifests, not inferred from a candidate list.
- Desktop `package-lock.json` / `Cargo.lock` and Android `gradle.lockfile` / `verification-metadata.xml` are not yet committed to `main`; #513 and #527 track reproducible lockfile integration.
- A lockfile does not prove a feature is wired. SBOM/license scans must be generated separately for Android, Desktop and Core Lite.
- Do not copy server-only dependencies into Android or Desktop. Do not add a dependency merely to make a table appear complete.

## 10. Evidence reviewed

- [Product topology](../architecture/PRODUCT_TOPOLOGY.md)
- [Dependency management policy](../architecture/DEPENDENCY_MANAGEMENT.md)
- [Desktop package manifest](../../apps/mother-desktop/package.json)
- [Desktop Rust manifest](../../apps/mother-desktop/src-tauri/Cargo.toml)
- [Core Lite Python manifest](../../apps/mother-core/pyproject.toml)
- [Android app manifest](../../apps/android/app/build.gradle)
- [Android build profile](../../apps/android/build.gradle)
- [Model Router implementation](../../apps/mother-core/src/glafira_core/model_router.py)
- [Android outbox scheduler](../../apps/android/app/src/main/java/com/glafira/mobile/sync/OutboxSyncScheduler.kt)
- [Android private-notes store](../../apps/android/app/src/main/java/com/glafira/mobile/PrivateNotesStore.kt)
- [Android outbox store](../../apps/android/app/src/main/java/com/glafira/mobile/sync/OutboxStore.kt)
- [Issue #314 — Android instrumentation](https://github.com/micronizationlab/glafira-open-source/issues/314)
- [Issue #518 — Android storage security](https://github.com/micronizationlab/glafira-open-source/issues/518)
