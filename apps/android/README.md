# Android v0.1 smoke-test shell

This is the first runnable Android target for v0.1 lifecycle CI. It is intentionally a small test shell, not the finished GLAFIRA UI and not yet wired to llama.cpp or FastAPI.

Instrumentation coverage:
- launcher starts and renders the visible title;
- the UI remains interactive while the emulator reports 5% battery;
- durable UI state survives a host-issued force-stop and a second instrumentation process.

The smoke and persistence checks are separate CI jobs and therefore use separate emulator instances. In the persistence job, CI installs the app APK and test APK once on one emulator, runs PersistedStateSeedTest to write Counter: 1, waits for that instrumentation process to exit, issues adb shell am force-stop com.glafira.mobile from the host runner, and then runs PersistedStateVerifyTest in a second instrumentation process without reinstalling either APK or clearing app data. The target app is never asked to force-stop itself from inside its instrumentation runner.

The workflow waits for Android package/activity services, verifies the instrumentation component is installed, and asserts that each invocation reports at least one passing test. A zero-test run is a CI failure, not a pass.

This is a lifecycle CI shell, not evidence of production UI completeness or physical-device battery behavior.


## Current Android + Mother Desktop integration-test target

The current owner-approved test pair is this GLAFIRA Android app on the phone and GLAFIRA Mother Desktop on the Windows laptop. Each is intended to have its own local core/runtime and SQLite. They communicate through Bridge using REST + WebSocket; a third GLAFIRA Server application is not part of this test setup. Android must remain locally usable while the laptop is off and automatically reconcile queued shared-data changes after reconnection. Mother Desktop wins conflicts only for shared synchronized records; Android-only local data remains local. See [ADR-0005](../../docs/architecture/adr/0005-android-mother-desktop-sync-policy.md).

**Important implementation boundary:** this README still describes the current smoke-test shell. The above is the target architecture, not a claim that the Android shell already contains a mobile Mother core, local AI runtime, SQLite-backed sync queue, Bridge pairing or synchronization implementation. Those remain implementation work and must be tracked in `docs/IMPLEMENTATION_REGISTER.md`.