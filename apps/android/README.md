# Android v0.1 instrumentation test shell

This is a small Android test shell, not the finished GLAFIRA UI and not yet wired to llama.cpp, FastAPI or the Windows Core Lite Bridge.

Instrumentation test sources are present under `app/src/androidTest`:
- launcher starts and renders the visible title;
- the UI remains interactive while the emulator reports 5% battery;
- durable UI state survives a host-issued force-stop and a second instrumentation process.

The persistence scenario is split between `PersistedStateSeedTest` and `PersistedStateVerifyTest`: the host must install the app and test APK once, run the seed test, issue `adb shell am force-stop com.glafira.mobile`, then run the verification test without reinstalling either APK or clearing app data. The target app is never asked to force-stop itself from inside its instrumentation runner.

**CI status:** the Android build workflow resolves the complete app dependency graph, generates candidate Gradle locks and SHA-256 verification metadata, and checks both files against the reviewed fingerprints in `gradle/dependency-metadata.sha256` before assembling either APK. It then runs the APK tasks without write flags. A changed version or artifact checksum fails before APK publication. The workflow also verifies the pinned Gradle 8.9 binary distribution checksum and uploads both APKs as a seven-day artifact. The workflow does not launch an emulator or execute instrumentation tests; those test sources are not current runtime-test evidence.

Build locally from this directory with `./gradlew :app:assembleDebug :app:assembleDebugAndroidTest` (Windows: `gradlew.bat :app:assembleDebug :app:assembleDebugAndroidTest`). The repository bootstrap scripts download the official Gradle 8.9 binary distribution once, verify its pinned SHA-256, and cache it under `GRADLE_USER_HOME`; no binary wrapper JAR is committed. The POSIX launcher uses Perl's kernel advisory file lock only when reclaiming an abandoned bootstrap lock; the lock is automatically released by the OS if the process exits or is killed. Windows uses a named .NET mutex and does not require Perl. This shell and its test sources do not demonstrate production UI completeness, Bridge connectivity, or physical-device battery behavior.


## Current Android + Windows Desktop integration target

The Stage 1 pair is this GLAFIRA Android app on the phone and GLAFIRA Server Desktop on the Windows laptop. **Windows Desktop hosts the only Stage 1 shared business Core:** Tauri 2 + React/TypeScript is its UI shell, Python 3.12/FastAPI Core Lite owns domain logic and SQLite, and Android is an authenticated client. Android must not become a second shared business Core. See [ADR-0010](../../docs/architecture/adr/0010-stage1-authority-model.md) and [ADR-0011](../../docs/architecture/adr/0011-core-lite-profile.md).

The intended connection is an authenticated Bridge over the local network using REST commands/queries and WebSocket updates. QR enrollment, Ed25519 device identity, TLS certificate/key pinning, short-lived sessions, scoped permissions and revocation are defined in [ADR-0013](../../docs/architecture/adr/0013-device-pairing-and-session-model.md). LAN discovery alone is never trust. The Core Lite code contains an optional restricted TLS Bridge listener and proof-bound device-session routes. The packaged Desktop supervisor can pass the explicit Bridge host, port, certificate and key settings, but the listener remains disabled by default and is enabled only when the complete opt-in configuration is supplied. Secure certificate/key provisioning, validation, rotation and revocation lifecycle remain outstanding. Android pairing is still **not implemented**: there is no camera scanner, protected installation-key lifecycle, signed claim/session client or end-to-end Bridge transport. The default Core Lite control endpoint remains loopback-only.

Windows Core Lite is authoritative for shared projects, memory, tasks, enrolled devices, permissions, accepted operations and durable receipts. Android remains authoritative only for device-local data such as its protected credential vault, private notes/drafts and device settings. The Android outbox is intended to retain unacknowledged shared operations until Core Lite returns a durable acknowledgement. Retries reuse the same operation ID and idempotency key; tombstones prevent stale deletion resurrection; expired uncertain operations are not replayed automatically. See [ADR-0012](../../docs/architecture/adr/0012-offline-sync-protocol.md).

**Current implementation boundary:** this repository still contains a lifecycle smoke-test shell with a local counter. It does not yet contain the Android operation outbox, Bridge client, pairing flow, device/session security, shared-data synchronization, or a production UI. The README describes the accepted target, not completed functionality. Track implementation evidence in `docs/IMPLEMENTATION_REGISTER.md`.

## Android device and background-work constraints

The reference Android device is Realme 8i with 4 GB RAM. Android-local LLM inference is experimental and disabled by default; it is not required for app startup, pairing, synchronization or acceptance. WorkManager is for deferrable/retryable maintenance and eventual sync, not urgent execution. A user-initiated operation that must continue promptly outside the foreground may use a policy-compliant Foreground Service with its required type/permissions, visible notification and cancellation behavior. See [ADR-0015](../../docs/architecture/adr/0015-temporary-component-policy.md).
