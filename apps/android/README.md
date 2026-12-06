# Android v0.1 smoke-test shell

This is the first runnable Android target for v0.1 lifecycle CI. It is intentionally a small test shell, not the finished GLAFIRA UI and not yet wired to llama.cpp or FastAPI.

Instrumentation coverage:
- launcher starts and renders the visible title;
- the UI remains interactive while the emulator reports 5% battery;
- durable UI state survives a host-issued force-stop and a second instrumentation process.

The smoke and persistence checks are separate CI jobs and therefore use separate emulator instances. In the persistence job, CI installs the app APK and test APK once on one emulator, runs PersistedStateSeedTest to write Counter: 1, waits for that instrumentation process to exit, issues adb shell am force-stop com.glafira.mobile from the host runner, and then runs PersistedStateVerifyTest in a second instrumentation process without reinstalling either APK or clearing app data. The target app is never asked to force-stop itself from inside its instrumentation runner.

The workflow waits for Android package/activity services, verifies the instrumentation component is installed, and asserts that each invocation reports at least one passing test. A zero-test run is a CI failure, not a pass.

This is a lifecycle CI shell, not evidence of production UI completeness or physical-device battery behavior.


## Current Android + Windows Desktop integration target

The Stage 1 pair is this GLAFIRA Android app on the phone and GLAFIRA Server Desktop on the Windows laptop. **Windows Desktop hosts the only Stage 1 shared business Core:** Tauri 2 + React/TypeScript is its UI shell, Python 3.12/FastAPI Core Lite owns domain logic and SQLite, and Android is an authenticated client. Android must not become a second shared business Core. See [ADR-0010](../../docs/architecture/adr/0010-stage1-authority-model.md) and [ADR-0011](../../docs/architecture/adr/0011-core-lite-profile.md).

The intended connection is an authenticated Bridge over the local network using REST commands/queries and WebSocket updates. QR enrollment, Ed25519 device identity, TLS certificate/key pinning, short-lived sessions, scoped permissions and revocation are defined in [ADR-0013](../../docs/architecture/adr/0013-device-pairing-and-session-model.md). LAN discovery alone is never trust. The Bridge listener and Android pairing are **not implemented yet**; the current Core Lite endpoint is loopback-only.

Windows Core Lite is authoritative for shared projects, memory, tasks, enrolled devices, permissions, accepted operations and durable receipts. Android remains authoritative only for device-local data such as its protected credential vault, private notes/drafts and device settings. The Android outbox is intended to retain unacknowledged shared operations until Core Lite returns a durable acknowledgement. Retries reuse the same operation ID and idempotency key; tombstones prevent stale deletion resurrection; expired uncertain operations are not replayed automatically. See [ADR-0012](../../docs/architecture/adr/0012-offline-sync-protocol.md).

**Current implementation boundary:** this repository still contains a lifecycle smoke-test shell with a local counter. It does not yet contain the Android operation outbox, Bridge client, pairing flow, device/session security, shared-data synchronization, or a production UI. The README describes the accepted target, not completed functionality. Track implementation evidence in `docs/IMPLEMENTATION_REGISTER.md`.

## Android device and background-work constraints

The reference Android device is Realme 8i with 4 GB RAM. Android-local LLM inference is experimental and disabled by default; it is not required for app startup, pairing, synchronization or acceptance. WorkManager is for deferrable/retryable maintenance and eventual sync, not urgent execution. A user-initiated operation that must continue promptly outside the foreground may use a policy-compliant Foreground Service with its required type/permissions, visible notification and cancellation behavior. See [ADR-0015](../../docs/architecture/adr/0015-temporary-component-policy.md).
