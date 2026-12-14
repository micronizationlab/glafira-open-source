from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "desktop-lockfile-baseline.yml"


class DesktopLockfilePromotionWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_promotion_is_limited_to_the_exact_maintenance_branch(self):
        self.assertIn("maintenance/desktop-lockfiles-513", self.workflow)
        self.assertIn('[[ "$target_branch" == "maintenance/desktop-lockfiles-513" ]]', self.workflow)
        self.assertIn("git check-ref-format --branch", self.workflow)
        self.assertNotIn('target_branch="main"', self.workflow)
        self.assertIn("workflow_dispatch:", self.workflow)

    def test_source_run_and_artifact_are_pinned_and_verified(self):
        self.assertIn('source_run_id="49234945050"', self.workflow)
        self.assertIn('source_artifact_id="16726661291"', self.workflow)
        self.assertIn('source_artifact_name="GLAFIRA-Desktop-Dependency-Lock-Baseline"', self.workflow)
        self.assertIn('expected_source_sha="3bb3fb677e8ff59083763b6568138a54adc05491"', self.workflow)
        self.assertIn('expected_source_branch="feat/desktop-model-router-settings-483"', self.workflow)
        self.assertIn('expected_artifact_digest="sha256:b6a40c5e4c381f980340a26d682944d3968278aff7fdad3d6b293035f287ef19"', self.workflow)
        for field in ("run_head", "run_branch", "run_status", "artifact_count"):
            self.assertIn('test "$' + field + '"', self.workflow)

    def test_only_the_two_desktop_lockfiles_can_be_staged(self):
        self.assertIn('current_npm="apps/mother-desktop/package-lock.json"', self.workflow)
        self.assertIn('current_cargo="apps/mother-desktop/src-tauri/Cargo.lock"', self.workflow)
        self.assertIn('expected="apps/mother-desktop/package-lock.json', self.workflow)
        self.assertIn("apps/mother-desktop/src-tauri/Cargo.lock", self.workflow)
        self.assertIn('actual="$(git diff --cached --name-only | sort)"', self.workflow)
        self.assertIn('git commit -s -m "chore(desktop): commit reviewed npm and Cargo lockfiles"', self.workflow)

    def test_existing_baseline_is_idempotent_and_partial_state_fails_closed(self):
        self.assertIn("cmp -s", self.workflow)
        self.assertIn("already present and identical", self.workflow)
        self.assertIn("partial Desktop lockfile baseline exists", self.workflow)
        self.assertIn("refusing implicit replacement", self.workflow)
        self.assertIn("REPLACE_EXISTING", self.workflow)

    def test_non_dispatch_events_do_not_reference_dispatch_only_inputs_context(self):
        self.assertIn("github.event.inputs.target_branch", self.workflow)
        self.assertIn("github.event.inputs.replace_existing", self.workflow)
        self.assertNotIn("|| inputs.", self.workflow)

    def test_write_permission_is_scoped_to_the_promotion_job(self):
        self.assertIn("contents: read", self.workflow)
        self.assertIn("contents: write", self.workflow)
        self.assertIn("persist-credentials: true", self.workflow)


if __name__ == "__main__":
    unittest.main()
