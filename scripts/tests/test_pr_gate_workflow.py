import re
import unittest
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "pr-gate.yml"


class PrGateWorkflowRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WORKFLOW.read_text(encoding="utf-8")

    def test_android_smoke_uses_explicit_bash_compatible_script(self):
        self.assertIn("script: |", self.source)
        self.assertGreaterEqual(self.source.count("script: |\n            set -eu"), 2)
        self.assertNotIn("script: |\n            set -euo pipefail", self.source)

    def test_android_instrumentation_requires_positive_test_count(self):
        self.assertEqual(self.source.count("python3 scripts/verify_instrumentation_output.py"), 2)

    def test_persistence_waits_for_smoke_success(self):
        block = re.search(r"(?ms)^  android-persistence:\n(.*?)(?=^  [a-z0-9-]+:\n|\Z)", self.source)
        self.assertIsNotNone(block)
        self.assertIn("needs: [changes, android-build, android-smoke]", block.group(1))
        self.assertIn("needs.android-smoke.result == 'success'", block.group(1))

    def test_kvm_is_required_in_both_emulator_jobs(self):
        self.assertEqual(self.source.count("KVM required; refusing slow software CPU emulation."), 2)

    def test_emulator_jobs_have_finite_timeouts(self):
        self.assertGreaterEqual(self.source.count("timeout-minutes: 15"), 2)
        self.assertGreaterEqual(self.source.count("emulator-boot-timeout: 900"), 2)

    def test_required_ci_rejects_failures_and_allows_only_non_applicable_skips(self):
        block = re.search(r"(?ms)^  required-ci:\n(.*)\Z", self.source)
        self.assertIsNotNone(block)
        self.assertIn("needs: [changes, static-checks, android-build, android-smoke, android-persistence]", block.group(1))
        for result in ("STATIC_RESULT", "ANDROID_BUILD_RESULT", "ANDROID_SMOKE_RESULT", "ANDROID_PERSISTENCE_RESULT"):
            self.assertIn(f'[[ "${result}" == "success" || "${result}" == "skipped" ]] ', block.group(1))
        self.assertIn("skipped", block.group(1))


if __name__ == "__main__":
    unittest.main()
