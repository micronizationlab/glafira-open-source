import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "pr-gate.yml"


class PrGateWorkflowRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WORKFLOW.read_text(encoding="utf-8")

    def test_instrumentation_is_blocked_until_real_product_readiness_is_attested(self):
        self.assertIn("android_instrumentation: " + "$" + "{{ steps.readiness.outputs.ready }}", self.source)
        self.assertIn("check_android_instrumentation_readiness.py", self.source)
        self.assertIn("needs.changes.outputs.android_instrumentation == 'true'", self.source)
        self.assertEqual(self.source.count("needs.changes.outputs.android_instrumentation == 'true'"), 2)

    def test_android_build_can_run_without_emulator_instrumentation(self):
        build = re.search(r"(?ms)^  android-build:\n(.*?)(?=^  android-smoke:\n|\Z)", self.source)
        self.assertIsNotNone(build)
        self.assertIn("assembleDebug assembleDebugAndroidTest testDebugUnitTest", build.group(1))
        smoke = re.search(r"(?ms)^  android-smoke:\n(.*?)(?=^  android-persistence:\n|\Z)", self.source)
        self.assertIsNotNone(smoke)
        self.assertIn("android_instrumentation", smoke.group(1))

    def test_emulator_jobs_are_finite_and_require_kvm(self):
        self.assertEqual(self.source.count("KVM required; refusing slow software CPU emulation."), 2)
        self.assertGreaterEqual(self.source.count("timeout-minutes: 15"), 2)
        self.assertGreaterEqual(self.source.count("emulator-boot-timeout: 900"), 2)

    def test_required_ci_accepts_only_success_or_non_applicable_skips(self):
        block = re.search(r"(?ms)^  required-ci:\n(.*)\Z", self.source)
        self.assertIsNotNone(block)
        for result in ("STATIC_RESULT", "ANDROID_BUILD_RESULT", "ANDROID_SMOKE_RESULT", "ANDROID_PERSISTENCE_RESULT"):
            expected = '[[ "' + "$" + result + '" == "success" || "' + "$" + result + '" == "skipped" ]]'
            self.assertIn(expected, block.group(1))
        self.assertIn("needs: [changes, static-checks, android-build, android-smoke, android-persistence]", block.group(1))


if __name__ == "__main__":
    unittest.main()
