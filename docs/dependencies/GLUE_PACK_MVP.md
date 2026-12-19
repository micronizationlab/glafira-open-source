# GLAFIRA Server-authoritative Core and Client Component Register

**Status:** evidence-backed implementation register, not a proposal to add every listed component.
**Reviewed:** 2026-12-18 against owner-accepted ADR-0010–ADR-0016, README, current manifests, committed lockfiles and source call sites.

## 1. Current product topology

The product architecture is **server-authoritative**. The server-hosted GLAFIRA Mother Core is the sole authority for shared data, identity, permissions, task lifecycle and accepted operations. Android and GLAFIRA Server Desktop are authenticated clients.

- **Mother Core:** server-hosted Python 3.12 / FastAPI modular monolith. The owner's own computer is the accepted initial physical server node; a rented VPS/paid cloud is not required or selected. Exact OS, CPU/GPU/RAM/storage and process supervisor remain open. Mother Core owns shared domain logic, policy enforcement, identity/session authority and durable operation state.
- **PostgreSQL:** required authoritative persistence for the product Mother Core. Mother Server now has a bounded loopback-only asyncpg 0.32.0 pool, migration ledger, advisory-locked versioned SQL bootstrap and SHA-256 drift checks. The initial migration creates only `glafira.system_metadata`; domain repositories, live PostgreSQL acceptance, backup/restore drills and authenticated remote Bridge access remain separate deployment/integration gates.
- **Server Desktop:** Tauri 2 + Rust + React/TypeScript authenticated Windows client. It provides the UI and approved administration surfaces; it does not host the product Core.
- **Android:** native Kotlin authenticated client. It owns only device-local data, protected credentials, private notes/drafts, permitted cache and bounded outbox state.
- **Bridge/API:** authenticated transport only. It does not own identity, permissions, shared state or durable acceptance.
- **Windows Core Lite:** current Python/FastAPI + SQLite implementation is a development/test harness only. Its local database, task APIs, model adapter, packaging and process supervisor are not product authority or production fallback.
- **Server model runtimes:** the three owner-selected autonomous language models are active product scope behind the mandatory Model Router. Exact model revisions, runtime, capacity, provenance and license gates follow ADR-0006 and PRODUCT_SCOPE_FREEZE.md; no arbitrary model fleet is selected.
- **Ollama server runtime (selected):** `Ollama official local HTTP API` ([upstream](https://github.com/ollama/ollama)) is the accepted self-hosted inference runtime in ADR-0001 for Qwen2.5-14B-Instruct, Qwen2.5-Coder-14B and Qwen2.5-Coder-7B. The planned Mother Server adapter is opt-in and IPv4-loopback-only, checks installed-model digest prefixes before generation, and never pulls model weights. Full immutable manifest digests, exact Ollama release, model snapshot provenance and hardware-capacity validation remain deployment gates; digest-prefix checks are not release pins.
- **Redis/Valkey:** optional transient coordination only; never the durable source of truth.

Stage 1 / Stage 2 are architecture and deployment labels, not a migration from Core Lite. Core Lite may continue to exercise contracts and adapters, but production clients authenticate to the server-hosted Mother Core.

Controlling evidence: [Product topology](../architecture/PRODUCT_TOPOLOGY.md), [ADR-0010](../architecture/adr/0010-stage1-authority-model.md), [ADR-0011](../architecture/adr/0011-core-lite-profile.md), [Desktop manifest](../../apps/mother-desktop/package.json), [Core Lite harness manifest](../../apps/mother-core/pyproject.toml), [Android manifest](../../apps/android/app/build.gradle).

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
| Tauri native shell | Tauri `2.13.1`; Rust edition `2021`; MSRV `1.94`; CI compiler `1.100.1`. [Upstream](https://github.com/tauri-apps/tauri) | MIT OR Apache-2.0 upstream | Windows desktop; native process, filesystem and OS integration. Keep credentials and privileged HTTP in Rust, never the WebView. | In `apps/mother-desktop/src-tauri/Cargo.toml`; Rust tests and Windows native build are CI gates. | Keep the CoreSupervisor interface replaceable; no direct renderer-to-Core HTTP. |
| Desktop UI foundation | React / React DOM `19.3.1`; Vite `8.4.1`; TypeScript `7.0.2`. [React](https://github.com/facebook/react), [Vite](https://github.com/vitejs/vite) | React MIT; Vite MIT; TypeScript Apache-2.0 | Windows WebView UI; low runtime overhead compared with a second embedded service. UI has no direct database or bearer-token authority. | In `apps/mother-desktop/package.json`; typecheck/build scripts are present. Full task/chat UI remains separate work. | React components remain behind the UI/domain command boundary. |
| Python Core Lite harness runtime | Python `3.12`; FastAPI `0.165.1`; Pydantic `2.14.4`; Uvicorn `0.55.0`; `argon2-cffi 25.1.0`; `cryptography 51.0.1`; build backend `setuptools 84.2.1`. [FastAPI](https://github.com/fastapi/fastapi), [Pydantic](https://github.com/pydantic/pydantic), [Uvicorn](https://github.com/encode/uvicorn), [cryptography](https://github.com/pyca/cryptography), [setuptools](https://github.com/pypa/setuptools) | FastAPI MIT; Pydantic MIT; Uvicorn BSD-3-Clause; argon2-cffi MIT; cryptography Apache-2.0/BSD-3-Clause with PyPI provenance for all 62 files; setuptools MIT, PyPI reports no provenance for 84.2.1 | Windows development/test process only; not the production Mother Core and not a shared-data authority. | Exact pins and PyPI SHA-256 hashes are in the harness `pyproject.toml`, `requirements.lock` and `packaging-requirements.lock`; hash-locked install, tests and wheel build verify the harness only. | Keep harness adapters isolated; production server runtime and PostgreSQL integration require separate implementation evidence. |
| Core Lite harness persistence | SQLite via Python standard library; logical schema version **24** on current main. [SQLite](https://sqlite.org) | Public domain | Development/test harness data only; never the product shared-data authority. Android and Server Desktop do not access this database. | In `glafira_core/database.py`; migration and repository tests run in harness CI. | Product Mother Core uses PostgreSQL as authoritative persistence; no production SQLite-to-PostgreSQL migration is implied. |
| Owner-managed memory harness | Core Lite SQLite memory domain v0.1; [ADR-0028](../architecture/adr/0028-owner-managed-memory-v01.md). | GLAFIRA project code; no third-party memory framework. | Owner-only harness memory, separate from chat, Android private notes, project/task records and task payloads. No model, agent or background process writes automatically. It is not the production shared-memory authority. | `owner_memory.py`, `owner_memory_api.py`, `test_owner_memory.py` and `test_owner_memory_api.py`; accepted ADR-0028. | Product shared memory belongs to Mother Core/PostgreSQL. Live harness SQLite at-rest encryption is not included in v0.1; ADR-0021 remains Proposed and requires owner decisions. |
| Desktop harness task queue | Owner-only native Tauri task-queue bridge and durable queue view; PR #549 and PR #567. | GLAFIRA project code; Tauri native boundary. | Safe task metadata/events only; no task payloads, lease tokens, worker IDs or effect internals. This currently exercises the Core Lite harness and is not product task authority. | Core Lite harness task API, native commands and Desktop queue view; PR #549/#567 tests and required CI passed. | Mother Core owns product task state. Worker execution and agent activation remain separate work (#502). |
| Desktop state and preferences plugins | Tauri Store `2.5.1` and Window State `2.5.1`; [upstream plugins workspace](https://github.com/tauri-apps/plugins-workspace) | Exact pins recorded in Cargo manifest/lock; runtime linkage is verified. Desktop Rust CycloneDX SBOM enumerates 448 resolved components, each with a declared license. Exact upstream MIT/Apache-2.0 license texts are archived and bound to pinned Store 2.5.1, Window State 2.5.1 and Updater 2.14.1 tags; human legal review remains pending. | Windows Desktop. Store persists only allowlisted non-sensitive active-page preference; Window State persists POSITION, SIZE and MAXIMIZED only (not visibility). | Both native plugins are registered in `main.rs`; Store is used by `ui_preferences.rs`; Window State is configured with explicit state flags. No duplicate preference/window-state implementation should be added. | Remove plugin registration and call sites independently; no domain data migration. |
| Desktop updater foundation | Tauri updater plugin `2.14.1`; owner-confirmed installation flow retained from PR #587. [Upstream](https://github.com/tauri-apps/plugins-workspace) | Upstream plugin license/provenance is tracked by dependency checks. | Windows update installation requires an authenticated owner session, explicit confirmation and verified recovery preparation. `tauri.conf.json` requires signed versions; protected release signing remains fail-closed until provisioned. | Exact pin in `apps/mother-desktop/src-tauri/Cargo.toml` and `Cargo.lock`; Builder registration in `main.rs`; signed-version and release-manifest configuration in `tauri.conf.json`. | Do not treat plugin presence as proof that the development/test harness has a production release path; signed harness candidate #589 and harness transaction wiring #303 remain open. Product Server Desktop update/rollback integration is a separate client-release task. |
| GLAFIRA Android brand and freshness primitives | Owner-approved GLAFIRA flower source adapted to Compose Canvas; AndroidX semantics and Compose UI tests already included in the app. | Project-owned source with owner-confirmed GLAFIRA platform-use permission; asset provenance in `docs/design/asset-ledger.csv`; no third-party ICQ artwork or added dependency. | Production components in `ui/components/GlafiraFlower.kt`; Notes home header renders `GlafiraFlowerLogo`; Shared screen uses `StatusFlower` for current/stale data freshness with explicit accessibility descriptions. Compose navigation UI test verifies both semantics. | Remove the composable call sites and component without data migration; archived source/SVG remain unchanged. |
| Android platform / language | Android Gradle Plugin `8.7.3`; Kotlin `2.0.21`; compile/target SDK `35`; min SDK `26`. [Kotlin](https://github.com/JetBrains/kotlin) | Kotlin Apache-2.0; AndroidX components Apache-2.0 | Android 8+ device target; native Kotlin, no Python runtime. | In `apps/android/build.gradle` and app manifest. APK build is covered; instrumentation execution remains a separate CI gate (#314). | Keep platform APIs behind Kotlin interfaces. |
| Android UI foundation | Compose BOM `2025.01.01` (Compose UI `1.7.7`); Material 3 `1.3.1`; Navigation Compose `2.8.8`; Activity Compose `1.10.1`; Lifecycle Runtime Compose `2.8.7`. [ADR-0022](../architecture/adr/0022-android-compose-ui-foundation.md), [AndroidX stable releases](https://developer.android.com/jetpack/androidx/versions/stable-channel) | Apache-2.0 | Native Kotlin UI on Android; reuses maintained AndroidX composition, controls, navigation and lifecycle APIs. No second UI runtime or custom navigation framework. | Integrated by merged PR #586: `MainActivity.kt` hosts `setContent { GlafiraApp(...) }`; `ui/GlafiraApp.kt` uses Material 3, Navigation Compose and lifecycle-aware StateFlow collection. `GlafiraComposeNavigationTest.kt` covers navigation. Dependency versions are pinned in `apps/android/gradle/libs.versions.toml`. | Keep screen/domain boundaries in composables and ViewModels. Future chat UI #501 must reuse this shell rather than create a second framework. |
| Pairing QR scanner | JourneyApps ZXing Android Embedded `4.3.0` + AndroidX Activity `1.10.1`. [ZXing upstream](https://github.com/journeyapps/zxing-android-embedded), [AndroidX Activity release](https://developer.android.com/jetpack/androidx/releases/activity) | ZXing MIT; AndroidX Activity Apache-2.0 | Android camera permission and one scan flow; no continuous camera service. Activity Result API is used through `ComponentActivity`; no second camera/barcode stack. | `apps/android/app/build.gradle` pins both components; `MainActivity` uses `ScanContract`; `PairingScanResultTest` covers cancellation, malformed/expired QR and valid payload awaiting explicit owner confirmation. Gradle dependency fingerprints are updated from the CI-generated graph. | Keep scanner behind the pairing activity contract; ZXing remains the scanner implementation. |
| Android outbox scheduling | Android platform `JobScheduler` / `JobService`; no WorkManager dependency. | Android platform API | Deferrable background work only. OEM/Doze policies prevent promising exact periodic execution. | `OutboxSyncScheduler.kt`, `OutboxSyncJobService.kt`; job revalidates owner/device/session before work. | WorkManager may be evaluated only if it materially simplifies lifecycle without weakening existing controls. |
| Core Lite harness model adapter | `LlamaCppRouter` adapter for an owner-installed llama.cpp server. [llama.cpp](https://github.com/ggml-org/llama.cpp) | llama.cpp MIT | Harness-local only; opt-in and disabled unless configured. It is not the production server model runtime and cannot authorize side effects. | Integrated by PR #588 in the harness: `glafira_core/model_router.py` validates and calls a loopback endpoint; `model_api.py` and Tauri harness settings cover the path. | Preserve the provider-neutral Model Router protocol; production server model runtimes are active product scope, but their exact adapters remain gated by the approved model decisions and resource/license/provenance evidence. |

## 4. Accepted architecture, not yet integrated

| Block | Accepted direction / license | Current gap and next action |
|---|---|---|
| PostgreSQL authoritative persistence | Required product store under ADR-0010 and ADR-0006. | Production Mother Core/PostgreSQL runtime, exact driver/ORM/migration versions, server backup/restore and operational acceptance are not yet integrated. Select SQLAlchemy/Alembic/asyncpg only through exact-version, license, provenance and security review. |
| Three owner-selected server model runtimes | Ollama is the selected server runtime under ADR-0001; Qwen2.5-14B-Instruct, Qwen2.5-Coder-14B and Qwen2.5-Coder-7B are the selected profiles. | Mother Core has a loopback-only Ollama adapter behind ModelRouter; it checks currently recorded digest prefixes, does not pull weights, and keeps model output untrusted. Full manifest digests, exact Ollama runtime release, model snapshots and hardware capacity remain deployment gates. |
| Core Lite request correlation | Selected for PR #681: Starlette `1.10.0` ASGI middleware contract plus Python standard-library `ContextVar` and UUID4. [Starlette](https://github.com/encode/starlette) | MIT; already present transitively through pinned FastAPI; no new package. | Core Lite HTTP metadata only; server-generated opaque request ID, no request-body capture or telemetry egress. | Pending PR #681: pure-ASGI middleware, `X-GLAFIRA-Request-ID` response header and concurrency/security regression tests. Not integrated until required checks pass. | Remove middleware/accessor without data migration; no persistent state. |
| TanStack Query | Accepted Desktop query/cache direction in ADR-0009; MIT. | Not present in `package.json`. Add only with the actual owner-facing data lifecycle/UI that needs it; no package version is approved by the ADR alone. |
| MCP Python SDK `2.3.0` | Owner-selected SDK family GLF-CAN-022; MIT. PyPI wheel SHA-256 `dd0c44c089d16453e8ae31a3877a0054d7a2314caaa81f5e0541b9b1734b2377`; signed source commit `2118f14f8a19bc158d8a1cf90af58d85d187f849`. | Upgrade only the isolated LangBot spike to `MCPServer` v2.3.0. This does not authorize production Core tool execution; signed manifests, publisher revocation, Core-owned permission/consent/audit and out-of-process sandbox remain mandatory. |
| Live owner-memory encryption and recovery | Proposed ADR-0021; owner decision required, not an accepted implementation direction. | Memory v0.1 is implemented, but live SQLite remains ordinary SQLite. Backup AES-256-GCM and the DPAPI-protected backup recovery key do not encrypt the live database. Resolve the owner decisions and select a reviewed component/approach before changing the live storage format; #487. |
| Signed Core Lite update distribution | Desktop updater foundation and owner-confirmed install flow are integrated (PR #587). | A separately signed Core Lite candidate remains open in #589; production checkpoint → candidate → health → confirmation/rollback wiring remains open in #303. Protected signing material is not provisioned; release publication must remain fail-closed. |
| Desktop task queue | Integrated native owner-only bridge and durable queue view (PR #549 and PR #567). | Feature is complete for safe metadata/event viewing and bounded owner actions. Worker execution/agent activation is a separate future task (#502); no local Desktop queue authority is introduced. |


## 5. Candidate / release proof gates

| Block | Upstream / license | Why it is not adopted yet | Required proof |
|---|---|---|---|
| SQLCipher Android | [SQLCipher for Android](https://github.com/sqlcipher/sqlcipher-android); exact distribution license/notice must be verified for the selected artifact. | Not in Android manifests. Current private-notes and outbox SQLite files are not database-encrypted. | Pin exact artifact; verify license/notices, native ABI coverage, Keystore key lifecycle, migration from existing plaintext stores, WAL/backup behavior and performance on the target device. #518. |
| Room | [AndroidX Room](https://developer.android.com/jetpack/androidx/releases/room); Apache-2.0. | Not installed; does not itself encrypt a database. | Evaluate only together with the selected encrypted-storage design and migration tests. |
| WorkManager | [AndroidX Work](https://developer.android.com/jetpack/androidx/releases/work); Apache-2.0. | Not installed. Current implementation uses platform JobScheduler. | Compare actual retry/constraint behavior and resource cost; do not promise exact execution times. |
| OpenTelemetry SDK | [OpenTelemetry](https://github.com/open-telemetry/opentelemetry-java); Apache-2.0. | No SDK/exporter integration is established by the current manifests. | Add only privacy-safe, opt-in local diagnostics with explicit export consent and bounded storage. |
| SQL sync / CRDT libraries | sqlite-sync, Loro, Automerge, yrs; verify each upstream license/version independently. | No selection. They must not create a second authority or bypass the Mother Core operation/ACK contract. | Controlled proof only after encryption, deletion, tombstone, schema-evolution and conflict semantics are demonstrated. |
| Vector search | sqlite-vec / pgvector; verify license and platform compatibility per profile. | Not needed for Stage 1 baseline. | Add only after measured retrieval need; Stage 1 starts with structured records and full-text retrieval. |

## 6. Deferred to Stage 2 or a measured need

- **Redis / Valkey:** optional transient coordination for the server profile only; never the durable source of truth or only copy of task state, checkpoint or result.
- **Docker / container orchestration:** server deployment/isolation only; not a Mother Desktop or Android runtime dependency.
- **pgvector, separate vector databases, graph stores and additional workflow engines:** deferred until a measured gap justifies their resource, operational and recovery cost.

## 7. Rejected for core/default distribution

- AGPL-3.0 components such as Grafana OSS and forktex-flow are not accepted into the core/default distribution under the current no-AGPL-in-core policy.
- Python/Flutter Android wrappers are excluded by the native Kotlin Android boundary.
- A second Android or Desktop shared-data authority, generic WebView HTTP proxy, direct renderer access to SQLite, or provider SDKs embedded in domain services are rejected architecture patterns.

## 8. Active workstream map

| Workstream | Current issue / next action |
|---|---|
| Android UI | Compose shell integrated by PR #586. Android chat UI #501 remains open and depends on the accepted chat authority/contracts, Tink crypto #591 and Mother Core chat runtime work; Core Lite chat runtime #611 is harness evidence only. |
| Android storage security | #518 define encrypted-at-rest storage and migration before production data. |
| Android background/pairing | QR scan migrated to ZXing ScanContract / Activity Result by PR #582. Remaining verification gap: #314 scoped emulator instrumentation lane. |
| Core Lite memory harness | Owner-managed memory v0.1 is integrated under accepted ADR-0028. It is not production shared-memory authority. Live harness SQLite at-rest encryption remains unimplemented; ADR-0021 is Proposed and still requires owner decisions (#487). |
| Model Router | Integrated by merged PR #588: owner-authenticated local llama.cpp settings, supervised restart/rollback and explicit loopback health probe. The adapter remains opt-in and provider-neutral; no model is required or enabled by default. |
| Desktop harness lifecycle | Core Lite process supervision and owner-task API are bounded and observable (PR #571; `task_api_runtime.py`, `test_task_api_runtime.py`; #488/#539). This is harness lifecycle evidence, not production Server Desktop client/server deployment. |
| Backup / recovery | #275 clean-environment restore drill and verified update checkpoint integration. |
| Supply chain | Android Gradle lockfile and verification metadata baseline is committed (#527 complete). Desktop `package-lock.json` and `Cargo.lock` are now present on main; their presence is not by itself proof of complete NOTICE/license review or a successful release baseline. |

## 9. Supply-chain evidence limits

- Direct dependency pins above are read from current manifests, not inferred from a candidate list.
- Android's `app/gradle.lockfile` and `gradle/verification-metadata.xml` are committed under `apps/android/` and fingerprinted by `gradle/dependency-metadata.sha256` (#527 complete). New Android dependency additions, such as the Tink E2EE candidate, still require an exact reviewed lock/verification update through the approved maintenance path; the existing baseline does not imply those new artifacts are already included.
- Desktop's `apps/mother-desktop/package-lock.json` (npm lockfile v3; 85 package records) and `apps/mother-desktop/src-tauri/Cargo.lock` (448 package entries) are present on main. New Desktop plugin additions must update the relevant manifest and lockfile together and regenerate dependency/SBOM/NOTICE evidence; lockfile presence alone is not license approval.
- A lockfile does not prove a feature is wired. SBOM/license scans must be generated separately for Android, Server Desktop, server-hosted Mother Core and the Core Lite harness.
- Do not copy server-only dependencies into Android or Desktop. Do not add a dependency merely to make a table appear complete.

## 9.1 Selected CI capability — Desktop lockfile promotion

| Capability | Upstream / version | License / provenance | Boundary and decision |
|---|---|---|---|
| SBOM generation | OWASP cdxgen 13.7.0 | [cdxgen](https://github.com/CycloneDX/cdxgen), Apache-2.0 tool; CI-only installation, exact tool and transitive tool licenses remain subject to dependency/notices audit. | Selected for Stage 1 Python, Node.js, Rust and Android Gradle lockfile-derived CycloneDX JSON. Runs with dependency installation disabled; Gradle uses `gradle-prefer-lockfile`. Desktop npm/Cargo inputs are accepted only from the verified immutable lockfile artifact. No runtime dependency is added. |
| GitHub Actions native job outputs, event contexts and per-job permissions | GitHub-hosted platform; no separately pinned runtime package. [Documentation](https://docs.github.com/en/actions) | First-party hosted platform capability; no third-party source code or package is added. | Selected for Issue #662. A read-only validation job consumes event metadata and verifies the exact PR, source run, artifact digest and target branch without checking out PR code. A separate writer receives `contents: write` only after validated outputs and can stage only the two Desktop lockfiles on `maintenance/desktop-lockfiles-513`. The workflow uses supported `push`, `workflow_run` and trusted `workflow_dispatch` events; it does not use `pull_request_target`. Regression tests and the exact artifact digest remain mandatory gates. |

## 10. Evidence reviewed

- [Product topology](../architecture/PRODUCT_TOPOLOGY.md)
- [Dependency management policy](../architecture/DEPENDENCY_MANAGEMENT.md)
- [Desktop package manifest](../../apps/mother-desktop/package.json)
- [Desktop Rust manifest](../../apps/mother-desktop/src-tauri/Cargo.toml)
- [Core Lite development/test-harness Python manifest](../../apps/mother-core/pyproject.toml)
- [Android app manifest](../../apps/android/app/build.gradle)
- [Android build profile](../../apps/android/build.gradle)
- [Model Router implementation](../../apps/mother-core/src/glafira_core/model_router.py)
- [Android outbox scheduler](../../apps/android/app/src/main/java/com/glafira/mobile/sync/OutboxSyncScheduler.kt)
- [Android private-notes store](../../apps/android/app/src/main/java/com/glafira/mobile/PrivateNotesStore.kt)
- [Android outbox store](../../apps/android/app/src/main/java/com/glafira/mobile/sync/OutboxStore.kt)
- [Issue #314 — Android instrumentation](https://github.com/micronizationlab/glafira-open-source/issues/314)
- [Issue #518 — Android storage security](https://github.com/micronizationlab/glafira-open-source/issues/518)


## 11. Reuse-first component review — 2026-12-17

The detailed source-backed review, license notes, exact compatibility blockers, adoption decisions and next-stage backlog are maintained in [Reuse-first component decisions and next-stage backlog](REUSE_FIRST_COMPONENT_DECISIONS_2026-12-17.md).

**Current server-authoritative result:** no additional third-party runtime dependency is approved by this review. PostgreSQL and the three owner-selected server model runtimes are required product-scope components, but production integration/deployment remains incomplete and exact runtime packages are not selected here. Existing Android platform APIs cover the current local outbox primitives: `SQLiteOpenHelper` and `JobScheduler` are used; Room and WorkManager are not installed. The principal candidates (SyncForge, WorkManager, Room, OkHttp CertificatePinner, py_webauthn, PyCasbin, OpenTelemetry and Tauri Stronghold/Notification/Store/WebSocket) remain unselected because they are not semantically equivalent, duplicate native APIs, require unresolved Owner inputs or lack a measured integration need.

**Immediate reuse:** keep the existing Tauri updater/store/window-state plugins, Python/FastAPI/Pydantic harness, Argon2/cryptography, Compose/ZXing, Android platform `JobScheduler`/`SQLiteOpenHelper`, GLAFIRA client outbox and provider-neutral Model Router boundary. Do not add a package only to make the dependency list look fuller.

**Supply-chain prerequisite:** Desktop npm and Cargo lockfiles are present on main. Before adding a Desktop plugin, verify exact-head manifest/lock consistency, Rust MSRV, platform permissions, direct/transitive licenses and NOTICE evidence; update SBOMs in the same focused integration task. Android dependency additions must update the committed Gradle lockfile and verification metadata. Core Lite harness additions must update both runtime/packaging locks and the license/SBOM evidence. Production Mother Core dependencies require their own server lockfiles, SBOM and license/provenance evidence.


## 11.1 Portfolio acquisition — official Tauri v2 plugin source cache (2026-12-17)

**Owner direction:** acquire reusable plugins across workstreams now; do not defer discovery or source acquisition because of Stage 1/041 boundaries.

- Upstream repository: [tauri-apps/plugins-workspace](https://github.com/tauri-apps/plugins-workspace), branch `v2`, pinned source revision `2f35a31883636d4522bb2e2f26d3389dd5cf0be4`.
- Official release index: [Tauri ecosystem releases](https://v2.tauri.app/release/); official platform index: [Tauri plugin support](https://v2.tauri.app/plugin/).
- Issue #1077 acquired all 30 official plugin crates and 27 published NPM wrappers in a separate source catalog. Artifact #17146911666 (SHA-256 `sha256:a09b48864f1c3d7044091636e8246b5d404080295e18f1a2ebfc3c3e671b2b61`, 142,958,508 bytes) contains the source cache, 720 transitive Cargo packages, 1 transitive NPM package, generated lockfiles and inventory. Direct and transitive package license metadata was complete (0 unknown entries); direct Cargo licenses are `Apache-2.0 OR MIT` and NPM licenses are `MIT OR Apache-2.0`.
- The catalog is not a runtime dependency. It does not add plugins to the Mother Desktop Builder, alter capabilities, or connect any plugin to Mother Core authority.
- Existing GLAFIRA overlaps to compare during the later audit: Windows `rfd` dialog use, Tauri Updater, Store and Window State. Mobile-only barcode scanner, biometric, geolocation, haptics and NFC packages are acquired for future Android review, not built into Windows Desktop.
- Exact package versions, lockfiles and package-level license metadata are emitted by the acquisition workflow. Missing metadata is reported as unknown; no license is inferred.

## 12.1 Python MCP host end-to-end testbed (2026-12-17)

- Reuses the already pinned MCP Python SDK `mcp==2.3.0` and `cryptography==46.0.5`; no package is added by this testbed.
- The test starts the separately packaged Python plugin host as a subprocess, uses MCP stdio transport, and invokes a signed ephemeral plugin through the SDK client.
- No TCP listener, Mother Core, Core Lite API, Bridge, Android/Desktop authority or user-data access is introduced.
- This is an isolated E2E validation harness, not a production sandbox or a new plugin runtime authority boundary.


## 13. Desktop native plugin integration — GLAFIRA_041 / 2026-12-17

- Tauri Store 2.5.1 persists only the non-sensitive active_page navigation preference through two typed Rust commands. The WebView receives no store:default permission and no generic key/value bridge.
- Tauri Window State 2.5.1 persists POSITION, SIZE and MAXIMIZED only; VISIBLE is excluded to preserve close-to-tray behavior.
- Tauri Updater is upgraded to 2.14.1; the existing signed-update flow remains unchanged.
- Tauri core/build/CLI are exact-pinned to 2.13.1 / 2.8.1 / 2.13.1. Rust compiler remains 1.100.1 and package MSRV is 1.94.
- Store is never used for Owner credentials, sessions, recovery material, device secrets, policy or authority state. No shell, HTTP, filesystem, SQL, WebSocket, Stronghold or notification plugin is added in this task.


### Lockfile line-ending normalization (verified)

- Source artifact 17140884919 remains byte-identical and is verified by SHA-256 `sha256:259b71887491c69e0b33cbb502f42d2978c194bf4831caaf3d74d19d8f3fd124` before extraction.
- Its package-lock.json is CRLF (source-file SHA-256 `19b2876a35442a47e9371061fb6eed7b2557f802462fa10ada030854d5ac878b`). After artifact verification, CRLF is normalized to LF only; parsed JSON is semantically identical. The committed LF file SHA-256 is `3dfc917189d15a680416bc10e5be14f9457949916c69ff2618436421b4adf991`.
- Cargo.lock is already LF and remains byte-identical to the source artifact.
- The promotion workflow now performs the same deterministic npm line-ending normalization after verifying the artifact digest and before writing the lockfiles.


## 14.1 Official Tauri notification native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-notification 2.8.1 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/notification) | MIT OR Apache-2.0; Windows, Linux, macOS, Android, iOS. | Selected for native Rust registration in Mother Desktop. No WebView capability is granted in this integration; feature-specific permissions and UI usage require a separate focused PR. |


## 14.4 Official Tauri dialog native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-dialog 2.9.0 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/dialog) | MIT OR Apache-2.0; Windows, Linux, macOS, Android, iOS. | Selected for native Rust registration. No WebView dialog or filesystem capability is granted; the existing Windows rfd usage remains unchanged. |

## 15. GitHub Actions workflow_run lockfile promotion

- Uses GitHub's built-in `workflow_run` platform event to promote the exact-head Cargo/npm lockfile artifacts emitted by a successful PR Gate run; no third-party runtime package or service is added.
- The privileged writer receives only the dedicated `GLAFIRA_GITHUB_TOKEN` repository secret with `contents:write`, `actions:read` and `pull-requests:read`.
- Before writing, it validates same-repository PR identity, exact base/head/merge SHA, artifact identity and SHA-256 digest, manifest equality and lockfile ancestry. It does not check out or execute PR code.
- The token push is restricted to the validated PR head branch; the workflow cannot write to `main`. Required checks must run on the promoted SHA.
- This is CI supply-chain plumbing only; it has no Mother Core, application runtime, user-data or plugin capability access.

## 14.3 Official Tauri opener native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-opener 2.7.3 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/opener) | MIT OR Apache-2.0; Windows, Linux, macOS, Android, iOS. | Selected for native Rust registration. No WebView opener permission is granted; user-facing open/reveal operations require a separate scoped PR. |

## 14.4 Official Tauri single-instance native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-single-instance 2.5.5 | [Immutable upstream release](https://github.com/tauri-apps/plugins-workspace/tree/128190689dbe59b59d344e01bf07b00862aa3791/plugins/single-instance) | MIT OR Apache-2.0; Windows, Linux, macOS. | Selected for native process-instance guarding. Callback intentionally ignores command-line arguments and working directory; optional deep-link support is disabled; no WebView capability is granted. |

## 14.5 Official Tauri OS native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-os 2.4.0 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/os) | MIT OR Apache-2.0; Windows, Linux, macOS, Android, iOS. | Selected for native Rust registration. No WebView OS-information capability is granted; renderer access requires a separate scoped feature PR. |

## 14.6 Official Tauri positioner native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-positioner 2.4.0 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/positioner) | MIT OR Apache-2.0; Windows, Linux, macOS. | Selected for native Rust registration. No renderer permission or tray event hook is added; existing tray/window behavior remains unchanged. |

## 14.7 Official Tauri global-shortcut native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-global-shortcut 2.4.1 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/global-shortcut) | MIT OR Apache-2.0; Windows, Linux, macOS. | Selected for native Rust registration only. No hotkeys are configured or captured and no WebView permission is granted; any user-facing shortcut requires a separate explicit task. |

## 14.8 Official Tauri clipboard-manager native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-clipboard-manager 2.5.0 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/clipboard-manager) | Official Tauri plugin; verify exact upstream license texts in the source inventory before release. | Selected for native Rust registration. Retain the existing clipboard permission boundary; no additional WebView capability is granted by this integration. |


## 14.8 Official Tauri autostart native plugin

| Component | Upstream / exact version | License / platform | Boundary and decision |
|---|---|---|---|
| tauri-plugin-autostart 2.7.0 | [Official source](https://github.com/tauri-apps/plugins-workspace/tree/v2/plugins/autostart) | MIT OR Apache-2.0; Windows, Linux, macOS. | Selected for native Rust registration only. Autostart remains disabled; no WebView permission is granted. Any startup toggle requires a separate owner-controlled feature PR. |


## 16. Owner-directed Mother Server bootstrap selection — 2026-12-19

This is a narrowly scoped owner-directed implementation selection for the first separately packaged server bootstrap. It does **not** claim that the production Mother Core is deployed or production-ready, and it does not add these dependencies to Core Lite.

| Component | Exact pin / upstream | License / provenance evidence | Server boundary and disposition |
|---|---|---|---|
| PostgreSQL async driver | `asyncpg==0.32.0`; [MagicStack/asyncpg](https://github.com/MagicStack/asyncpg) | Apache-2.0; PyPI publishes SHA-256 hashes and provenance attestations for release artifacts. | Selected by owner for `apps/mother-server` only. Python 3.12 Linux/Windows platform wheel hashes and sdist hash are pinned in its independent lock. |
| OpenTelemetry SDK | `opentelemetry-sdk==1.46.2`; [OpenTelemetry Python](https://github.com/open-telemetry/opentelemetry-python) | Apache-2.0; PyPI artifact hashes recorded for SDK, API and matching semantic conventions. | Selected by owner for in-process tracing/metrics providers only. No exporter, collector or outbound telemetry is enabled. |
| Structured logging | `structlog==24.4.0`; [hynek/structlog](https://github.com/hynek/structlog) | MIT; PyPI wheel SHA-256 pinned. | Selected by owner for JSON structured logs to stdout. Secrets and request payloads are excluded. |
| Existing ASGI framework | FastAPI `0.165.1`; [fastapi/fastapi](https://github.com/fastapi/fastapi) | MIT; exact pin already present in the repository's Core Lite baseline and reused unchanged. | Reused in the independent Mother Server package; Core Lite manifest is not modified. |
| Existing ASGI process server | Uvicorn `0.55.0`; [encode/uvicorn](https://github.com/encode/uvicorn) | BSD-3-Clause; exact pin already present in the repository's Core Lite baseline and reused unchanged. | Reused as the server process entrypoint; independently locked in `apps/mother-server`. |

The independent server lock also pins the resolved FastAPI, Pydantic, Starlette, OpenTelemetry API/semantic-conventions and test-client dependency graph with SHA-256 hashes. License metadata is recorded as evidence, not a substitute for the pending human legal review. PostgreSQL remains the only authoritative shared-data store; Core Lite remains a development/test harness.
