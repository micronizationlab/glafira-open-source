# Android v0.1 smoke-test shell

This is the first runnable Android target for v0.1 lifecycle CI. It is intentionally a small test shell, not the finished GLAFIRA UI and not yet wired to llama.cpp or FastAPI.

Instrumentation coverage:
- launcher starts and a real first frame is drawn;
- the UI remains interactive while the emulator reports 5% battery;
- durable UI state survives a real force-stop and a separate instrumentation relaunch.

The process-death check is split across two instrumentation invocations. The first invocation runs the ordered smoke suite and writes the counter as its final test. Only after that instrumentation process exits does the workflow issue `adb shell am force-stop`; a second, fresh instrumentation invocation verifies the persisted counter. Invoking force-stop from inside the instrumentation process can kill the runner itself and produce a false test failure.

The workflow also waits for Android package/activity services before running tests and asserts that each instrumentation invocation executed at least one test. A zero-test run is a CI failure, not a pass.

This is a lifecycle CI shell, not evidence of production UI completeness or physical-device battery behavior.
