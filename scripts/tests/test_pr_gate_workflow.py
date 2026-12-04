import unittest
from pathlib import Path

from scripts.run_unit_tests import TEST_GROUPS

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "pr-gate.yml"


class PrGateWorkflowRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WORKFLOW.read_text(encoding="utf-8")

    def test_candidate_validation_uses_unprivileged_pull_request_event(self):
        self.assertIn("pull_request:", self.source)
        self.assertNotIn("pull_request_target:", self.source)
        self.assertIn("permissions:\n  contents: read", self.source)
        self.assertNotIn("secrets.", self.source)

    def test_checkout_does_not_persist_credentials(self):
        self.assertIn("uses: actions/checkout@v4", self.source)
        self.assertIn("persist-credentials: false", self.source)

    def test_pull_request_checks_merge_ref_and_manual_run_checks_triggering_ref(self):
        expected = "ref: ${{ github.event_name == 'pull_request' && format('refs/pull/{0}/merge', github.event.pull_request.number) || github.ref }}"
        self.assertIn(expected, self.source)
        self.assertIn("Checkout triggering ref without persisting credentials", self.source)
        self.assertIn("workflow_dispatch:", self.source)

    def test_python_runner_is_required_and_design_token_suite_is_explicit(self):
        self.assertIn("python scripts/run_unit_tests.py", self.source)
        self.assertIn(("tests", "test_design_token_validation.py"), TEST_GROUPS)
        self.assertIn(("scripts/tests", "test_*.py"), TEST_GROUPS)
        self.assertIn(("scripts/bots/tests", "test_*.py"), TEST_GROUPS)

    def test_static_validators_remain_required(self):
        for command in (
            "python scripts/validate_architecture_contracts.py",
            "python scripts/check_licenses.py --strict",
            "python scripts/validate_design_tokens.py docs/design/tokens.json",
            "python scripts/verify_wcag_contrast.py docs/design/tokens.json",
        ):
            self.assertIn(command, self.source)

    def test_android_build_and_emulator_tests_remain_out_of_this_gate(self):
        self.assertNotIn("assembleDebug", self.source)
        self.assertNotIn("connectedAndroidTest", self.source)
        self.assertNotIn("emulator", self.source)
        self.assertNotIn("android-smoke:", self.source)
        self.assertNotIn("android-persistence:", self.source)


if __name__ == "__main__":
    unittest.main()
