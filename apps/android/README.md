# Android v0.1 smoke-test shell

This is the first runnable Android target for v0.1 lifecycle CI. It is intentionally a small test shell, not the finished GLAFIRA UI and not yet wired to llama.cpp or FastAPI.

Instrumentation coverage:
- launcher starts and a real first frame is drawn;
- the UI remains interactive while the emulator reports 5% battery;
- durable UI state survives a real force-stop and a separate instrumentation relaunch.

The process-death check is deliberately split across separate instrumentation invocations. The test process must exit before the workflow issues `adb shell am force-stop`; invoking `am force-stop` from inside the instrumentation process can kill the runner itself and produce a false test failure. The final verification starts a fresh instrumentation invocation and checks that the persisted counter is restored.

This is a lifecycle CI shell, not evidence of production UI completeness or physical-device battery behavior.
