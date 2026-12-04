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

    def test_pull_request_validation_uses_the_event_merge_tree(self):
        self.assertIn("refs/pull/${{ github.event.pull_request.number }}/merge", self.source)
        self.assertIn("test_merge_sha: ${{ steps.current.outputs.test_merge_sha }}", self.source)
        self.assertNotIn("ref: ${{ needs.changes.outputs.head_sha }}", self.source)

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

    def test_required_ci_requires_static_and_conditionally_requires_android_jobs(self):
        block = re.search(r"(?ms)^  required-ci:\n(.*)\Z", self.source)
        self.assertIsNotNone(block)
        self.assertIn('test "$STATIC_RESULT" = "success"', block.group(1))
        self.assertIn('if [[ "$ANDROID_REQUIRED" == "true" ]]', block.group(1))
        self.assertIn('if [[ "$ANDROID_REQUIRED" == "true" && "$INSTRUMENTATION_REQUIRED" == "true" ]]', block.group(1))
        self.assertIn('test "$ANDROID_SMOKE_RESULT" = "success"', block.group(1))
        self.assertIn('test "$ANDROID_PERSISTENCE_RESULT" = "success"', block.group(1))

    def test_policy_gate_explicitly_loads_pr_audit_tests(self):
        self.assertIn("python -m unittest scripts.bots.tests.test_pr_audit -v", self.source)


if __name__ == "__main__":
    unittest.main()
