import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "trusted-pr-policy-audit.yml"
PUBLISHER = ROOT / "scripts" / "bots" / "publish_required_ci.py"


class TrustedRequiredCiWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.publisher = PUBLISHER.read_text(encoding="utf-8")

    def test_pending_and_final_publishers_use_trusted_events(self):
        self.assertIn("pull_request_target:", self.workflow)
        self.assertIn('workflows: ["PR Gate", "Review Event Relay"]', self.workflow)
        self.assertIn("publish-required-ci-pending:", self.workflow)
        self.assertIn("publish-required-ci-final:", self.workflow)
        self.assertIn("github.event.workflow_run.event == 'pull_request'", self.workflow)
        final = self.workflow.split("  publish-required-ci-final:", 1)[1].split("  resolve:", 1)[0]
        self.assertNotIn("concurrency:", final)

    def test_write_permission_is_scoped_to_trusted_publisher_jobs(self):
        pending = self.workflow.split("  publish-required-ci-pending:", 1)[1].split("  publish-required-ci-final:", 1)[0]
        final = self.workflow.split("  publish-required-ci-final:", 1)[1].split("  resolve:", 1)[0]
        self.assertIn("statuses: write", pending)
        self.assertIn("statuses: write", final)
        self.assertNotIn("statuses: write", self.workflow.split("jobs:", 1)[0])

    def test_publishers_checkout_default_branch_without_persisting_credentials(self):
        sections = (
            self.workflow.split("  publish-required-ci-pending:", 1)[1].split("  publish-required-ci-final:", 1)[0],
            self.workflow.split("  publish-required-ci-final:", 1)[1].split("  resolve:", 1)[0],
        )
        for section in sections:
            self.assertIn("github.event.repository.default_branch", section)
            self.assertIn("persist-credentials: false", section)
            self.assertIn("python scripts/bots/publish_required_ci.py", section)

    def test_publisher_uses_only_live_api_metadata_and_never_pr_artifacts(self):
        self.assertNotIn("actions/download-artifact", self.workflow)
        self.assertIn("actions/workflows/pr-gate.yml/runs", self.publisher)
        self.assertIn("actions/runs/", self.publisher)
        self.assertIn("pulls/", self.publisher)
        self.assertNotIn("git fetch", self.publisher)
        self.assertNotIn("checkout", self.publisher.lower())

    def test_fork_and_stale_run_guards_are_present(self):
        self.assertIn("fork PRs retain the existing no-status behavior", self.publisher)
        self.assertIn("A newer PR Gate run or rerun exists", self.publisher)
        self.assertIn("exact matching PR head/base/source record", self.publisher)
        self.assertIn("exactly one PR identity record", self.publisher)
        self.assertIn("base SHA", self.publisher)
        self.assertIn("Trusted pending; base=", self.publisher)
        self.assertIn("No matching trusted pending attestation", self.publisher)
        self.assertIn("pull_request_target", self.publisher)
        self.assertIn("workflow_run", self.publisher)


if __name__ == "__main__":
    unittest.main()
