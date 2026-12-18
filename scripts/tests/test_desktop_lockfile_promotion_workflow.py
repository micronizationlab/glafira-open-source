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

    def test_manual_dispatch_and_guarded_maintenance_push_are_promotion_triggers(self):
        events = self.workflow.split("on:\n", 1)[1].split("permissions:\n", 1)[0]
        self.assertIn("workflow_dispatch:", events)
        self.assertNotIn("workflow_run:", events)
        self.assertIn("push:", events)
        self.assertIn("- maintenance/desktop-lockfiles-513", events)
        self.assertNotIn("\n  pull_request:", events)
        self.assertIn('EVENT_REF" = "refs/heads/main"', self.validation)
        self.assertIn('EVENT_REF" = "refs/heads/maintenance/desktop-lockfiles-513"', self.validation)
        self.assertIn("[promote-desktop-lockfiles]", self.validation)
        self.assertIn("[dry-run-desktop-lockfile-promotion]", self.validation)

    def test_dispatch_pins_the_exact_reviewed_source_candidate(self):
        for value in (
            'default: "50110337649"',
            'default: "17140884919"',
            'default: "sha256:259b71887491c69e0b33cbb502f42d2978c194bf4831caaf3d74d19d8f3fd124"',
            'default: "b0f1cd9e3547013fce943cdd22a903a816c60ffb"',
            'default: "maintenance/desktop-lockfiles-513"',
            "GLAFIRA-Desktop-Dependency-Lock-Baseline",
        ):
            self.assertIn(value, self.workflow)

    def test_read_only_job_verifies_source_run_artifact_and_manifest_parity(self):
        self.assertIn("contents: read", self.validation)
        self.assertNotIn("contents: write", self.validation)
        self.assertNotIn("actions/checkout", self.validation)
        for value in (
            "SOURCE_RUN_ID", "SOURCE_SHA", "SOURCE_BRANCH", "ARTIFACT_ID",
            "ARTIFACT_DIGEST", ".head_sha", ".head_branch", ".conclusion",
            ".head_repository.full_name", ".expired == false",
            "apps/mother-desktop/package.json",
            "apps/mother-desktop/src-tauri/Cargo.toml",
        ):
            self.assertIn(value, self.validation)
        self.assertIn("maintenance/desktop-lockfiles-513", self.validation)

    def test_validation_requires_one_open_maintenance_pr_and_absent_lockfiles(self):
        self.assertIn("pulls?state=open", self.validation)
        self.assertIn("test \"$(jq 'length'", self.validation)
        self.assertIn("Refusing to overwrite existing lockfile", self.validation)
        self.assertIn('echo "ready=true"', self.workflow)

    def test_writer_is_separately_permission_scoped_and_gated(self):
        self.assertIn("needs: validate-candidate", self.writer)
        self.assertIn("needs.validate-candidate.outputs.ready == 'true'", self.writer)
        self.assertIn("contents: write", self.writer)
        self.assertIn("ref: maintenance/desktop-lockfiles-513", self.writer)
        self.assertIn("persist-credentials: true", self.writer)
        self.assertNotIn("contents: write", self.validation)

    def test_writer_revalidates_live_pr_and_source_before_write(self):
        for value in (
            "BRANCH_SHA", "PR_NUMBER", "SOURCE_RUN_ID", "ARTIFACT_ID",
            "ARTIFACT_DIGEST", "SOURCE_SHA", "SOURCE_BRANCH",
            'test "$(jq -r \'.head.sha\' "$RUNNER_TEMP/live-pr.json")" = "$BRANCH_SHA"',
            "GLAFIRA-Desktop-Dependency-Lock-Baseline",
        ):
            self.assertIn(value, self.writer)

    def test_downloaded_archive_digest_and_exact_file_set_are_verified(self):
        self.assertIn("sha256sum --check --status", self.writer)
        self.assertIn('expected="$(printf', self.writer)
        self.assertIn('actual="$(find "$RUNNER_TEMP/candidate"', self.writer)
        self.assertIn("package-lock.json", self.writer)
        self.assertIn("src-tauri/Cargo.lock", self.writer)

    def test_only_two_lockfiles_are_written_and_pushed_to_maintenance_branch(self):
        self.assertIn("test ! -e apps/mother-desktop/package-lock.json", self.writer)
        self.assertIn("test ! -e apps/mother-desktop/src-tauri/Cargo.lock", self.writer)
        self.assertIn("git diff --cached --name-only", self.writer)
        self.assertIn("git commit -s", self.writer)
        self.assertIn("git push origin HEAD:maintenance/desktop-lockfiles-513", self.writer)
        self.assertNotIn("\ngit push origin HEAD:main\n", self.writer)

    def test_push_writer_uses_pinned_source_inputs_without_dispatch_context(self):
        for value in (
            "ARTIFACT_ID: ${{ inputs.artifact_id || '17140884919' }}",
            "ARTIFACT_DIGEST: ${{ inputs.artifact_digest || 'sha256:259b71887491c69e0b33cbb502f42d2978c194bf4831caaf3d74d19d8f3fd124' }}",
            "SOURCE_SHA: ${{ inputs.source_sha || 'b0f1cd9e3547013fce943cdd22a903a816c60ffb' }}",
        ):
            self.assertIn(value, self.writer)

    def test_promotion_does_not_wait_for_statuses_that_require_the_promoted_files(self):
        self.assertNotIn("required-ci", self.workflow)
        self.assertNotIn("trusted-pr-policy-audit", self.workflow)


if __name__ == "__main__":
    unittest.main()
