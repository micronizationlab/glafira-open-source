# GLAFIRA Stage 1 component register
**Status:** evidence-based register; not an authorization to add dependencies.
**Reviewed against:** `main` at `01a0eaea25779e642c9fd5bd3facb76dc54fb603` (2026-12-13).
**Normative topology:** [ADR-0010](../architecture/adr/0010-stage1-authority-model.md), [ADR-0011](../architecture/adr/0011-core-lite-profile.md), [ADR-0012](../architecture/adr/0012-offline-sync-protocol.md), [ADR-0013](../architecture/adr/0013-device-pairing-and-session-model.md), [ADR-0014](../architecture/adr/0014-model-router-boundary.md), [ADR-0015](../architecture/adr/0015-temporary-component-policy.md), [ADR-0016](../architecture/adr/0016-stage1-owner-authentication-cryptography.md), and [Product Topology](../architecture/PRODUCT_TOPOLOGY.md).
> **Stage 1 is a local Windows integration build:** Tauri 2 + React/TypeScript Desktop shell, separate Python 3.12/FastAPI Core Lite process, and SQLite owned exclusively by Core Lite. Android is an authenticated Bridge client with explicitly device-local storage and a bounded outbox. No rented server, hosted Mother Core, PostgreSQL, Redis, Docker, Ollama or LLM is required. Full Mother Core/PostgreSQL is Stage 2.
This register distinguishes architecture decisions from installed dependencies and executable integration. A manifest entry proves declaration, not that a feature is wired or verified. A candidate entry does not authorize installation.
## 1. Current Stage 1 component and profile status
| Area / component | Evidence in current repository | Status | Boundary, cost and exit path |
|---|---|---|---|
| **Windows Desktop: Tauri** | `apps/mother-desktop/src-tauri/Cargo.toml`: Tauri `2.13.0`, updater `2.13.3`; `tauri.conf.json` packages Core Lite resources and requires signed updater versions | **Integrated** | Native shell, narrow OS integration and supervised Core Lite lifecycle only; no business authority. Tauri is Apache-2.0 OR MIT. Tauri remains the Stage 2 client shell. |
| **Desktop UI: React / TypeScript / Vite** | `apps/mother-desktop/package.json`: React/React DOM `19.3.1`, TypeScript `7.0.2`, Vite `8.4.1`, Tauri API/CLI `2.13.0` | **Integrated** | Existing frontend stack, not a pending UI ADR. React/Vite are MIT; TypeScript is Apache-2.0. Exact direct versions are declared, but npm's transitive graph is not committed yet; see #513. |
| **Python Core Lite** | `apps/mother-core/pyproject.toml`: Python `>=3.12,<3.13`; FastAPI `0.165.1`, cryptography `46.0.3`, argon2-cffi `25.1.0`; hash-pinned `requirements.lock` | **Integrated / locked** | Sole Stage 1 business layer. FastAPI is MIT; cryptography is Apache-2.0/BSD-3-Clause; exact transitive provenance is enforced by the lock and CI. Stage 2 retains domain interfaces and replaces deployment adapters. |
| **SQLite / Python sqlite3** | Core Lite database module uses Python's standard-library `sqlite3`; ADR-0011 assigns exclusive database ownership to Core Lite | **Selected and integrated** | Durable Stage 1 authority; SQLite is public domain. Renderer and Android never open the Core database. Stage 2 migration target is PostgreSQL, preserving operation IDs, receipts and tombstones. |
| **Android platform baseline** | `apps/android/build.gradle`: AGP `8.7.3`, Kotlin Android `2.0.21`; app targets compile SDK 35, min SDK 26, target SDK 35 | **Integrated** | Native Kotlin app. No Python runtime or server database packages in the APK. |
| **ZXing Android Embedded** | `apps/android/app/build.gradle`: `com.journeyapps:zxing-android-embedded:4.3.0`; pairing QR path in `MainActivity.kt`; payload parser and pairing client have JVM tests | **Integrated and used** | Apache-2.0. QR-only pairing scanner; no CameraX/ML Kit replacement is needed. Current main still uses deprecated `IntentIntegrator`; `ScanContract` cannot compile without the missing AndroidX Activity dependency, which conflicts with #514's explicit no-new-dependency boundary. [PR #526](https://github.com/micronizationlab/glafira-open-source/pull/526) was closed without merge; #514 remains open pending an owner-approved scope change. |
| **Android background scheduling** | `OutboxSyncScheduler.kt` uses Android `JobScheduler` and revalidates owner/session grants before batches | **Integrated and used** | Platform API; bounded, deferrable outbox scheduling. Do not add WorkManager as a second scheduler without measured need and an explicit migration task. |
| **Android local SQLite stores** | `PrivateNotesStore.kt` uses `SQLiteOpenHelper`; outbox/cache use app-owned SQLite stores | **Integrated; encryption gap open** | Device-local only. Current stores are not SQLCipher databases. Preserve records during any future encryption migration; see #518. |
| **Android Keystore / device identity** | Pairing identity uses Android Keystore-backed signing keys; ADR-0013 defines device-bound identity and scoped sessions | **Platform mechanism integrated** | No separate crypto library required for key custody. Keystore invalidation/re-enrollment and recovery must remain explicit. |
| **Jetpack Compose** | Accepted UI baseline in ADRs, but `apps/android/app/build.gradle` applies only Android/Kotlin plugins and declares no Compose plugin/UI dependencies; main Activity is Views-based | **Accepted, not integrated** | Migration is tracked by #496. Use incremental screen-by-screen migration; do not describe Compose as shipped or add an unpinned dependency batch. Measure APK/build impact in its implementation task. |
| **Room** | No Room dependency or Room database in the Android app manifest/source reviewed | **Not selected / not integrated** | Do not add as a second abstraction around existing SQLite stores. Evaluate only with the approved encrypted-storage design and migration proof. |
| **SQLCipher for Android** | No SQLCipher artifact in the Android manifest; #518 requires ABI, key lifecycle, migration and Realme 8i performance evidence | **Security/release gate; not adopted** | No version or artifact selected. Native ABI/APK size and startup/CRUD overhead are unknown. Do not claim Android local data is encrypted at rest or release an unverified migration. |
| **Core Lite Model Router / llama.cpp** | `model_router.py` contains `DisabledModelRouter` and `LlamaCppRouter`; `app.py` wires the opt-in adapter; #475 is closed | **Integrated, opt-in; disabled by default** | MIT upstream runtime; owner-installed `llama-server`, literal IPv4 loopback only, bounded requests and no cloud fallback. No runtime or model weights are bundled. The adapter is replaceable behind Model Router. |
| **Android local inference** | No Android native llama.cpp runtime or model artifact integrated in the Android app | **Not integrated / release-gated** | Do not infer Android inference from the Core Lite adapter. Realme 8i memory, thermal, battery and storage gates apply before any Android runtime is selected. |
| **OpenTelemetry API** | `opentelemetry-api==1.46.0` appears in `requirements.lock`, but is not a direct `pyproject.toml` dependency; no SDK/exporter integration is established by that lock entry | **Unverified / not a wired observability feature** | Apache-2.0 API package. No exporter endpoint or telemetry egress is approved. Retain only if a source-level callsite and privacy-safe, owner-controlled instrumentation are demonstrated. |
| **Windows backup crypto** | Core Lite backup uses AES-256-GCM archives and Windows CurrentUser DPAPI-protected recovery-key storage | **Integrated for backup archives** | Does not encrypt live SQLite records automatically. Owner-memory encryption/recovery is separately tracked by #487; do not conflate archive encryption with database encryption. |
## 2. Dependency reproducibility and provenance
| Profile | Current evidence | Gap / action |
|---|---|---|
| Python Core Lite | `apps/mother-core/requirements.lock` is present and hash-pinned; direct versions are declared in `pyproject.toml` | Continue locked installs, `pip check`, license/provenance checks and Core Lite wheel verification. |
| Android | `apps/android/gradle/dependency-metadata.sha256` names `app/gradle.lockfile` and `gradle/verification-metadata.xml`, but both files are absent from current `main` | CI regenerates candidate metadata rather than checking committed files. Separate fix is tracked by [#527](https://github.com/micronizationlab/glafira-open-source/issues/527). |
| Server Desktop | `package.json` and `Cargo.toml` declare versions, but `package-lock.json` and `src-tauri/Cargo.lock` are absent from current `main`; Fast CI currently generates them | Separate fix is tracked by [#513](https://github.com/micronizationlab/glafira-open-source/issues/513). |
| Distributables | Android APK, Windows Desktop bundle and Python Core Lite wheel have distinct manifests/build paths | Generate profile-specific SBOM, license and provenance evidence. Do not merge product graphs into one synthetic manifest. |
A fingerprint file is not a substitute for the referenced lock/verification files. A lockfile proves a resolved graph, not that a dependency is used by executable code. Build plugins, runtime packages, native binaries and model weights require separate provenance records.
## 3. Stage 1 security, resource and integration rules
1. **One shared authority:** Core Lite owns shared/project data, shared tasks, device enrollment, permissions, accepted operations and durable receipts. Desktop renderer and Android are clients.
2. **Offline Android:** device-local vault, settings, private notes/drafts and OS-authorized phone capabilities remain local. Shared Core Lite operations stay pending until authenticated, reauthorized and durably acknowledged.
3. **No duplicate scheduler:** the current outbox path uses JobScheduler. WorkManager is best-effort for deferrable work and is not installed; do not introduce both without measured benefit.
4. **No unproven encryption:** Android Keystore protects device keys, but does not transparently encrypt SQLite. SQLCipher is not adopted; #518 owns the proof and migration design. Windows backup AES-GCM does not prove live-memory encryption; #487 owns that decision.
5. **No mandatory model:** Core Lite starts with DisabledModelRouter. The local llama.cpp adapter is explicit opt-in and loopback-only. No model weights, external inference provider, GPU or Ollama service is required for Stage 1.
6. **No speculative data engine:** no CRDT, separate vector database, graph database, Room migration, second workflow engine or Redis queue is selected for Stage 1. Add only when an accepted requirement and benchmark justify it.
7. **No silent external egress:** exporters, cloud backup, push notification and remote providers remain disabled unless a separate owner-approved capability and data-sharing boundary permits them.
## 4. Stage 2 only / deferred components
| Component | Stage 1 disposition | Re-evaluation trigger / replacement path |
|---|---|---|
| PostgreSQL | **Stage 2 only** | Replace Core Lite SQLite persistence behind repository/transaction interfaces after Stage 1 Android↔Windows proof. |
| Redis / Valkey | **Not required** | Optional Stage 2 ephemeral coordination only; never the durable task/operation source of truth. |
| Server Qwen model profiles / multi-model serving | **Stage 2 only** | Model Router remains the stable interface; model weights, licenses, capacity and hardware require separate review. |
| WorkManager | **Deferred** | Reconsider only if JobScheduler has a measured functional gap; migrate rather than run competing schedulers. |
| Compose | **Accepted baseline; implementation pending** | #496; migrate existing screens incrementally. |
| SQLCipher | **Unadopted security gate** | #518; select only after exact artifact/license/ABI/key lifecycle/migration and physical-device measurements pass. |
| Persistent owner-memory encryption | **Design/approval work open** | #487; must not silently reuse backup encryption assumptions or alter #485 implementation scope. |
| Owner-facing local Model Router settings | **UI pending** | #483 consumes the existing #475 adapter; must preserve disabled-by-default and loopback-only behavior. |
| Privacy-safe observability | **Not wired** | Select SDK/exporter only after source callsites, redaction, retention, resource cost and explicit egress behavior are defined. |
## 5. Explicit non-selections
- No Stage 1 server-hosted Mother Core, PostgreSQL, Redis, Docker, rented server or required LLM.
- No Ollama baseline for Stage 1.
- No Android Python/Flutter runtime or Python speech wrapper.
- No CameraX/ML Kit replacement for the existing ZXing QR scanner.
- No WorkManager added alongside JobScheduler without a measured migration case.
- No SQLCipher, Room, Compose, Hilt/Koin, OkHttp/Ktor or serialization framework added merely because it appears in an earlier candidate list.
- No CRDT engine, vector database, graph database or standalone workflow/broker service without a separate domain need and ADR.
- No AGPL/source-available component in the core/default distribution under the current license policy.
- No automatic cloud backup, telemetry export, push notification or remote access.
## 6. Evidence and upstream references
- [Product Topology](../architecture/PRODUCT_TOPOLOGY.md)
- [Implementation Register](../IMPLEMENTATION_REGISTER.md)
- [Dependency Management Policy](../architecture/DEPENDENCY_MANAGEMENT.md) — policy alignment follow-up: [#528](https://github.com/micronizationlab/glafira-open-source/issues/528)
- [ZXing Android Embedded 4.3.0](https://github.com/journeyapps/zxing-android-embedded) — Apache-2.0; `ScanContract` is the recommended Activity Result API.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) — MIT; runtime is owner-installed and not bundled.
- [Tauri](https://github.com/tauri-apps/tauri) — Apache-2.0 OR MIT.
- [React](https://github.com/facebook/react) — MIT.
- [Vite](https://github.com/vitejs/vite) — MIT.
- [TypeScript](https://github.com/microsoft/TypeScript) — Apache-2.0.
- [FastAPI](https://github.com/fastapi/fastapi) — MIT.
- [Pydantic](https://github.com/pydantic/pydantic) — MIT.
- [cryptography](https://github.com/pyca/cryptography) — Apache-2.0 OR BSD-3-Clause.
- [SQLite](https://sqlite.org/) — public domain.
- [Android Keystore](https://developer.android.com/privacy-and-security/keystore) — Android platform facility.
- [Android WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — candidate only; not currently used.
- [SQLCipher for Android](https://github.com/sqlcipher/sqlcipher-android) — evaluated only; no artifact/version adopted.
This register records current evidence and does not change architecture, add dependencies or authorize release claims. Update it when the relevant implementation PR is merged and the exact manifest/source/CI evidence changes.