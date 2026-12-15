from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "desktop-lockfile-baseline.yml"


class DesktopLockfilePromotionWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.validation = cls.workflow.split("  validate-candidate:\n", 1)[1].split(
            "\n  promote-reviewed-candidate:\n", 1
        )[0]
        cls.writer = cls.workflow.split("  promote-reviewed-candidate:\n", 1)[1]

    def test_read_only_validation_job_always_starts_without_checkout_or_write_permission(self):
        self.assertIn("validate-candidate:", self.workflow)
        self.assertNotIn("\n    if:", self.validation)
        self.assertIn("contents: read", self.validation)
        self.assertNotIn("contents: write", self.validation)
        self.assertNotIn("actions/checkout", self.validation)
        self.assertIn("promotion_ready=false", self.validation)
        self.assertIn("not_applicable()", self.validation)
        self.assertIn('gh api --method GET "repos/$GITHUB_REPOSITORY/pulls"', self.validation)
        self.assertNotIn("pull_request_target", self.workflow)
        self.assertNotIn("\n  pull_request:", self.workflow)
        self.assertIn('EVENT_REF" == "refs/heads/main"', self.validation)

    def test_writer_is_gated_by_successful_read_only_job_outputs(self):
        self.assertIn("needs: validate-candidate", self.writer)
        self.assertIn(
            "needs.validate-candidate.outputs.promotion_ready == 'true'",
            self.writer,
        )
        self.assertIn("contents: write", self.writer)
        self.assertIn(
            "ref: ${{ needs.validate-candidate.outputs.branch }}",
            self.writer,
        )
        self.assertIn(
            "group: desktop-lockfile-writer-${{ needs.validate-candidate.outputs.pr_number }}",
            self.writer,
        )

    def test_read_only_job_checks_exact_pr_statuses_source_run_and_artifact(self):
        for required in (
            "required-ci",
            "trusted-pr-policy-audit",
            "49234945050",
            "16726661291",
            "GLAFIRA-Desktop-Dependency-Lock-Baseline",
            "3bb3fb677e8ff59083763b6568138a54adc05491",
            "feat/desktop-model-router-settings-483",
            "sha256:b6a40c5e4c381f980340a26d682944d3968278aff7fdad3d6b293035f287ef19",
            "artifact_count",
            "apps/mother-desktop/package.json",
            "apps/mother-desktop/src-tauri/Cargo.toml",
        ):
            self.assertIn(required, self.validation)

    def test_unrelated_events_and_fork_prs_exit_before_writer(self):
        self.assertIn("Workflow run is not an approved promotion trigger.", self.validation)
        self.assertIn("Push is outside the dedicated maintenance branch.", self.validation)
        self.assertIn("Event is not applicable to Desktop lockfile promotion.", self.validation)
        self.assertIn("promotion_ready=false", self.validation)
        self.assertIn("if: ${{ needs.validate-candidate.outputs.promotion_ready == 'true' }}", self.writer)

    def test_only_supported_non_pr_target_events_are_configured(self):
        event_block = self.workflow.split("on:\n", 1)[1].split("permissions:\n", 1)[0]
        self.assertIn("push:", event_block)
        self.assertIn("workflow_run:", event_block)
        self.assertIn("workflow_dispatch:", event_block)
        self.assertNotIn("pull_request:", event_block)
        self.assertNotIn("pull_request_target:", event_block)
        for output in ("source_run_id", "artifact_id", "artifact_name", "artifact_digest", "source_sha", "source_branch"):
            self.assertIn(f"{output}: ${{{{ steps.validate.outputs.{output} }}}}", self.workflow)

    def test_writer_revalidates_live_pr_and_required_statuses_after_checkout(self):
        for required in (
            "Checkout only the validated maintenance branch",
            "EXPECTED_HEAD_SHA",
            "EXPECTED_MERGE_SHA",
            "test \"$required_ci\" = \"success\"",
            "test \"$trusted_audit\" = \"success\"",
            "test \"$TARGET_BRANCH\" = \"maintenance/desktop-lockfiles-513\"",
        ):
            self.assertIn(required, self.writer)

    def test_downloaded_archive_digest_and_exact_file_set_are_verified(self):
        self.assertIn("sha256sum --check --status", self.writer)
        self.assertIn("expected_files=", self.writer)
        self.assertIn("actual_files=", self.writer)
        self.assertIn("package-lock.json", self.writer)
        self.assertIn("src-tauri/Cargo.lock", self.writer)

    def test_only_the_two_desktop_lockfiles_can_be_staged_or_pushed(self):
        self.assertIn('current_npm="apps/mother-desktop/package-lock.json"', self.writer)
        self.assertIn('current_cargo="apps/mother-desktop/src-tauri/Cargo.lock"', self.writer)
        self.assertIn('expected="apps/mother-desktop/package-lock.json', self.writer)
        self.assertIn("apps/mother-desktop/src-tauri/Cargo.lock", self.writer)
        self.assertIn('actual="$(git diff --cached --name-only | sort)"', self.writer)
        self.assertIn('git push origin "HEAD:$TARGET_BRANCH"', self.writer)
        self.assertNotIn('target_branch="main"', self.workflow)

    def test_dispatch_inputs_use_event_safe_context_for_every_trigger(self):
        self.assertIn("github.event.inputs.target_branch", self.workflow)
        self.assertIn("github.event.inputs.replace_existing", self.workflow)
        self.assertNotIn("${{ inputs.", self.workflow)

    def test_existing_baseline_is_idempotent_and_replacement_requires_manual_dispatch(self):
        self.assertIn("already present and identical", self.writer)
        self.assertIn("partial Desktop lockfile baseline exists", self.writer)
        self.assertIn("refusing implicit replacement", self.writer)
        self.assertIn("INPUT_REPLACE_EXISTING", self.validation)
        self.assertIn("replace_existing=true", self.validation)


if __name__ == "__main__":
    unittest.main()
