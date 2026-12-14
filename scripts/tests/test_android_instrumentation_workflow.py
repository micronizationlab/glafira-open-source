from __future__ import annotations

import unittest
from pathlib import Path

from scripts.classify_ci_scope import classify_paths


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github/workflows/fast-ci.yml").read_text(encoding="utf-8")
FULL_CI = (ROOT / ".github/workflows/full-ci.yml").read_text(encoding="utf-8")
ANDROID_FULL = (ROOT / ".github/workflows/android-build.yml").read_text(encoding="utf-8")
RUNNER = (ROOT / "scripts/run_android_instrumentation.sh").read_text(encoding="utf-8")


class AndroidInstrumentationWorkflowTests(unittest.TestCase):
    def test_only_android_scoped_paths_select_the_emulator_lane(self) -> None:
        android = classify_paths(["apps/android/app/src/main/AndroidManifest.xml"])
        core = classify_paths(["apps/mother-core/src/glafira_core/app.py"])
        desktop = classify_paths(["apps/mother-desktop/src/App.tsx"])

        self.assertTrue(android["run_android"])
        self.assertFalse(core["run_android"])
        self.assertFalse(desktop["run_android"])
        self.assertTrue(core["run_core_lite"])
        self.assertTrue(desktop["run_desktop"])

    def test_android_fast_ci_installs_the_pinned_api_33_system_image(self) -> None:
        self.assertIn('"system-images;android-33;google_apis;x86_64"', WORKFLOW)
        self.assertIn('"platforms;android-33"', WORKFLOW)
        self.assertIn("timeout-minutes: 60", WORKFLOW)

    def test_broad_full_ci_does_not_enable_the_emulator_lane(self) -> None:
        self.assertIn("./.github/workflows/android-build.yml", FULL_CI)
        self.assertNotIn("system-images;android-33", ANDROID_FULL)
        self.assertNotIn("connectedDebugAndroidTest", ANDROID_FULL)
        self.assertNotIn("run_android_instrumentation.sh", ANDROID_FULL)

    def test_readiness_gate_prevents_emulator_install_and_boot(self) -> None:
        readiness = WORKFLOW.index("Check Android instrumentation readiness")
        install = WORKFLOW.index("Install Android API 33 emulator image when ready")
        instrumentation = WORKFLOW.index("Run Android API 33 instrumentation suite")
        blocked = WORKFLOW.index("Record instrumentation readiness block")
        self.assertLess(readiness, install)
        self.assertLess(install, instrumentation)
        self.assertLess(readiness, blocked)
        self.assertIn("scripts/check_android_instrumentation_readiness.py", WORKFLOW)
        self.assertGreaterEqual(
            WORKFLOW.count("if: steps.instrumentation-readiness.outputs.ready == 'true'"),
            2,
        )
        self.assertIn("if: steps.instrumentation-readiness.outputs.ready != 'true'", WORKFLOW)
        self.assertIn("NOT APPLICABLE", WORKFLOW)

    def test_instrumentation_runs_after_dependency_baseline_and_jvm_tests(self) -> None:
        baseline = WORKFLOW.index("Verify reviewed Gradle dependency fingerprints before tests")
        jvm_tests = WORKFLOW.index(":app:testDebugUnitTest")
        instrumentation = WORKFLOW.index("Run Android API 33 instrumentation suite")
        self.assertLess(baseline, jvm_tests)
        self.assertLess(jvm_tests, instrumentation)
        self.assertIn(":app:installDebug :app:installDebugAndroidTest", RUNNER)
        self.assertIn("run_instrumentation notClass", RUNNER)
        self.assertIn("am force-stop com.glafira.mobile", RUNNER)
        self.assertIn("INSTRUMENTATION_CODE: -1", RUNNER)
        self.assertIn("INSTRUMENTATION_STATUS_CODE: -2", RUNNER)
        self.assertIn("FAILURES!!!", RUNNER)
        self.assertNotIn("INSTRUMENTATION_CODE: 0", RUNNER)
        self.assertNotIn(":app:connectedDebugAndroidTest", RUNNER)
        ordinary = RUNNER.index("run_instrumentation notClass")
        seed = RUNNER.index('run_instrumentation class "com.glafira.mobile.PersistedStateSeedTest"')
        force_stop = RUNNER.index("am force-stop com.glafira.mobile")
        verify = RUNNER.index('run_instrumentation class "com.glafira.mobile.PersistedStateVerifyTest"')
        self.assertLess(ordinary, seed)
        self.assertLess(seed, force_stop)
        self.assertLess(force_stop, verify)

        android_start = WORKFLOW.index("  android-apk:")
        core_start = WORKFLOW.index("  core-lite:")
        android_job = WORKFLOW[android_start:core_start]
        self.assertIn("if: ${{ inputs.run_android }}", android_job)
        self.assertIn("bash scripts/run_android_instrumentation.sh", android_job)
        step_start = android_job.index("      - name: Run Android API 33 instrumentation suite")
        step_end = android_job.find("\n      - name:", step_start + 1)
        if step_end < 0:
            step_end = len(android_job)
        instrumentation_step = android_job[step_start:step_end]
        self.assertNotIn("continue-on-error", instrumentation_step)

    def test_emulator_boot_tests_and_shutdown_are_bounded(self) -> None:
        self.assertIn("timeout --kill-after=10s 120", RUNNER)
        self.assertIn("BOOT_DEADLINE=$((SECONDS + 300))", RUNNER)
        self.assertIn("INSTRUMENTATION_DEADLINE=$((SECONDS + 1200))", RUNNER)
        self.assertIn("INSTRUMENTATION_DEADLINE - SECONDS", RUNNER)
        self.assertIn('timeout --kill-after=15s "$remaining"', RUNNER)
        self.assertIn("force_stop_timeout=15", RUNNER)
        self.assertIn('timeout --kill-after=5s "$force_stop_timeout"', RUNNER)
        self.assertNotIn("timeout --kill-after=15s 1200", RUNNER)
        self.assertIn("timeout --kill-after=10s 60", RUNNER)
        self.assertIn("trap cleanup EXIT", RUNNER)
        self.assertIn("capture_failure_diagnostics", RUNNER)
        self.assertIn("emulator_process_is_running", RUNNER)
        self.assertIn('wait "$EMULATOR_PID"', RUNNER)
        self.assertIn('input keyevent 82', RUNNER)
        self.assertIn("screen_off_timeout 1800000", RUNNER)

    def test_adb_calls_and_emulator_process_exit_have_individual_bounds(self) -> None:
        self.assertIn('timeout --kill-after=5s 5 "$ADB" get-state', RUNNER)
        self.assertIn('timeout --kill-after=5s 15 "$ADB" logcat', RUNNER)
        self.assertIn('timeout --kill-after=5s 15 "$ADB" start-server', RUNNER)
        self.assertIn('timeout --kill-after=5s 10 "$ADB" shell getprop', RUNNER)
        self.assertIn('timeout --kill-after=5s 15 "$ADB" shell settings put', RUNNER)
        self.assertIn('timeout --kill-after=5s 15 "$ADB" shell input keyevent 82', RUNNER)
        self.assertIn('kill -TERM "$EMULATOR_PID"', RUNNER)
        self.assertIn('kill -KILL "$EMULATOR_PID"', RUNNER)
        self.assertIn('Emulator process remains after bounded forced termination', RUNNER)

    def test_failure_diagnostics_are_uploaded_without_skipping_the_test(self) -> None:
        self.assertIn("if: failure() && steps.instrumentation-readiness.outputs.ready == 'true'", WORKFLOW)
        self.assertIn("GLAFIRA-Android-API33-Instrumentation-Failure-", WORKFLOW)
        self.assertIn("glafira-api33-logcat.txt", WORKFLOW)
        self.assertIn("androidTests/connected/", WORKFLOW)
        self.assertNotIn("continue-on-error: true\n        run: bash scripts/run_android_instrumentation.sh", WORKFLOW)


if __name__ == "__main__":
    unittest.main()
