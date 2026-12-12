# Android v0.1 instrumentation test shell

This is the Stage 1 Android client MVP, not the finished GLAFIRA UI. It includes device-local private notes and a QR-based device pairing-claim flow for the Windows Core Lite Bridge. Shared project/task synchronization is not yet integrated.

Instrumentation test sources are present under `app/src/androidTest`:
- launcher starts and renders the visible title;
- the UI remains interactive while the emulator reports 5% battery;
- durable UI state survives a host-issued force-stop and a second instrumentation process.

The persistence scenario is split between `PersistedStateSeedTest` and `PersistedStateVerifyTest`: the host must install the app and test APK once, run the seed test, issue `adb shell am force-stop com.glafira.mobile`, then run the verification test without reinstalling either APK or clearing app data. The target app is never asked to force-stop itself from inside its instrumentation runner.

**CI status:** the Android build workflow resolves the complete app dependency graph, generates candidate Gradle locks and SHA-256 verification metadata, and checks both files against the reviewed fingerprints in `gradle/dependency-metadata.sha256` before assembling either APK. It then runs the APK tasks without write flags. A changed version or artifact checksum fails before APK publication. The workflow also verifies the pinned Gradle 8.9 binary distribution checksum and uploads both APKs as a seven-day artifact. The workflow does not launch an emulator or execute instrumentation tests; those test sources are not current runtime-test evidence.

Build locally from this directory with `./gradlew :app:assembleDebug :app:assembleDebugAndroidTest` (Windows: `gradlew.bat :app:assembleDebug :app:assembleDebugAndroidTest`). The repository bootstrap scripts download the official Gradle 8.9 binary distribution once, verify its pinned SHA-256, and cache it under `GRADLE_USER_HOME`; no binary wrapper JAR is committed. The POSIX launcher uses Perl's kernel advisory file lock only when reclaiming an abandoned bootstrap lock; the lock is automatically released by the OS if the process exits or is killed. Windows uses a named .NET mutex and does not require Perl. This shell and its test sources do not demonstrate production UI completeness, Bridge connectivity, or physical-device battery behavior.


## Current Android + Windows Desktop integration target

The Stage 1 pair is this GLAFIRA Android app on the phone and GLAFIRA Server Desktop on the Windows laptop. **Windows Desktop hosts the only Stage 1 shared business Core:** Tauri 2 + React/TypeScript is its UI shell, Python 3.12/FastAPI Core Lite owns domain logic and SQLite, and Android is an authenticated client. Android must not become a second shared business Core. See [ADR-0010](../../docs/architecture/adr/0010-stage1-authority-model.md) and [ADR-0011](../../docs/architecture/adr/0011-core-lite-profile.md).

The intended connection is an authenticated Bridge over the local network using typed REST operations and later synchronization updates. QR enrollment, Ed25519 device identity, TLS certificate pinning, short-lived sessions, scoped permissions and revocation are defined in [ADR-0013](../../docs/architecture/adr/0013-device-pairing-and-session-model.md). LAN discovery alone is never trust. Core Lite contains an optional restricted TLS Bridge listener and proof-bound device-session routes. The packaged Desktop supervisor passes only explicit opt-in Bridge settings; the listener remains disabled by default. Owner-controlled certificate provisioning, validation, rotation and disable/revocation are implemented, with Windows EFS protection for managed TLS private keys. Android now scans the owner-generated QR code, creates a non-exportable Ed25519 identity in Android Keystore, pins the QR-provided TLS certificate, and submits a signed one-time pairing claim. A successful HTTP 202 response means **pending owner approval only**; it does not grant trust or issue a device session. The default Core Lite control endpoint remains loopback-only.

Windows Core Lite is authoritative for shared projects, memory, tasks, enrolled devices, permissions, accepted operations and durable receipts. Android remains authoritative only for device-local data such as its protected credential vault, private notes/drafts and device settings. The Android outbox is intended to retain unacknowledged shared operations until Core Lite returns a durable acknowledgement. Retries reuse the same operation ID and idempotency key; tombstones prevent stale deletion resurrection; expired uncertain operations are not replayed automatically. See [ADR-0012](../../docs/architecture/adr/0012-offline-sync-protocol.md).

**Current implementation boundary:** the Android app provides device-local private-note create/edit/delete and the signed QR pairing-claim flow. The bounded SQLite outbox and allowlisted shared project/task payload schema are present as local primitives; private notes are deliberately excluded from synchronization. Core Lite exposes owner-authorized project/task operation intake and durable receipts, but Android does not yet deliver outbox operations over the network, verify durable ACKs, retry automatically, reconcile cursors/tombstones or perform full resync. Full Android session renewal/revocation UX, shared project/task UI and production-ready user journeys are also incomplete. Track implementation evidence in `docs/IMPLEMENTATION_REGISTER.md`.

## Android API compatibility

Stage 1 is an internal/offline distribution for the owner's Android 13 reference device. The reviewed SDK policy is:

- `compileSdk 34` — build-time API surface, one level above the reference OS to retain toolchain/dependency compatibility.
- `targetSdk 33` — Android 13 runtime compatibility behavior for the current internal distribution; this is not a Play Store publication target.
- `minSdk 26` — installation and device-local functionality remain available on older supported Android versions.
- API 33 is the reference emulator/device baseline for future instrumentation once the separate readiness gate is cleared. A newer emulator matrix is not required for the current Stage 1 acceptance.

The current Ed25519 Android Keystore identity implementation requires **Android 13 / API 33 or later**. On API 26–32, the app may install and local private notes remain available, but protected device identity creation and Bridge pairing are unsupported and must fail closed; no software-key fallback is provided. The reference Realme 8i running Android 13 meets the current pairing API requirement. This compatibility boundary must be revisited before claiming Bridge support across the full declared minSdk range. API 35 is not part of the Stage 1 SDK or CI baseline.

## Android device and background-work constraints

The reference Android device is Realme 8i with 4 GB RAM. Android-local LLM inference is experimental and disabled by default; it is not required for app startup, pairing, synchronization or acceptance. WorkManager is for deferrable/retryable maintenance and eventual sync, not urgent execution. A user-initiated operation that must continue promptly outside the foreground may use a policy-compliant Foreground Service with its required type/permissions, visible notification and cancellation behavior. See [ADR-0015](../../docs/architecture/adr/0015-temporary-component-policy.md).
