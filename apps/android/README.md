# Android v0.1 smoke-test shell

This is the first runnable Android target for v0.1 lifecycle CI. It is intentionally a small test shell, not the finished GLAFIRA UI and not yet wired to llama.cpp or FastAPI.

Instrumentation coverage:
- launcher starts and a real first frame is drawn;
- a durable UI counter survives force-stop and process relaunch;
- the UI remains interactive while the emulator reports 5% battery.

The battery case simulates the OS battery state; it does not reproduce every OEM power-saver policy. Physical-device testing on the minimum supported phone is still required.

Build/test from repository root:
- gradle -p apps/android assembleDebug assembleDebugAndroidTest
- gradle -p apps/android connectedDebugAndroidTest

Toolchain: JDK 17, Gradle 8.9, AGP 8.7.3, Kotlin 2.0.21, compile/target SDK 35, min SDK 26.