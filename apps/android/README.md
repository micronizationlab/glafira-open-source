# Android v0.1 smoke-test shell

This is the first runnable Android target for v0.1 lifecycle CI. It is intentionally a small test shell, not the finished GLAFIRA UI and not yet wired to llama.cpp or FastAPI.

Instrumentation coverage:
- launcher starts, the in-process activity view tree contains the visible title, and a captured screenshot contains non-background pixels within that title view's on-screen bounds;
- the UI remains interactive while the emulator reports 5% battery;
- durable UI state survives a real force-stop and a separate instrumentation relaunch.

The workflow builds and installs the app APK and test APK once. It then runs the ordered smoke suite with `adb shell am instrument`; the final test writes the counter. Only after that instrumentation process exits does the workflow issue `adb shell am force-stop`. A second `am instrument` invocation verifies the persisted counter without reinstalling either APK or clearing app data. The first-frame test checks pixels inside the located title view's bounds rather than relying on system-UI pixels or an app-written marker that could run before child content is drawn. Invoking force-stop from inside the instrumentation process can kill the runner itself and produce a false test failure.

The workflow waits for Android package/activity services, verifies the instrumentation component is installed, and asserts that each invocation reports at least one passing test. A zero-test run is a CI failure, not a pass.

This is a lifecycle CI shell, not evidence of production UI completeness or physical-device battery behavior.
