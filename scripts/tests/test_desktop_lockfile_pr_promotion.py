from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "desktop-lockfile-pr-promotion.yml"


class DesktopLockfilePrPromotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.validate = cls.workflow.split(
            "- name: Validate triggering PR and exact workflow run", 1
        )[1].split("- name: Download and verify exact lockfile artifact", 1)[0]
        cls.download = cls.workflow.split(
            "- name: Download and verify exact lockfile artifact", 1
        )[1].split(
            "- name: Commit only lockfiles to the exact PR head", 1
        )[0]
        cls.writer = cls.workflow.split(
            "- name: Commit only lockfiles to the exact PR head", 1
        )[1]

    def test_closed_pull_request_is_a_successful_noop(self):
        self.assertIn("""jq -r '.state' "$RUNNER_TEMP/pr.json" """, self.validate)
        self.assertIn('echo "skip=true" >> "$GITHUB_OUTPUT"', self.validate)
        self.assertIn("PR is already closed", self.validate)
        self.assertIn("steps.validate.outputs.skip != 'true'", self.download)
        self.assertIn("steps.validate.outputs.skip != 'true'", self.writer)

    def test_workflow_run_payload_uses_supported_repository_identity_fields(self):
        self.assertIn('test "$RUN_HEAD_REPO" = "$GH_REPO"', self.validate)
        self.assertIn('test "$(jq -r \'.head.repo.full_name // ""\' "$RUNNER_TEMP/pr.json")" = "$GH_REPO"', self.validate)
        self.assertNotIn("pr_head_repo", self.validate)
        self.assertNotIn(".[0].head.repo.full_name", self.validate)

    def test_run_without_desktop_lockfile_artifact_is_a_successful_noop(self):
        self.assertIn('if [[ "$artifact_count" == "0" ]]', self.validate)
        self.assertIn("did not produce a Desktop lockfile baseline", self.validate)
        self.assertIn('test "$artifact_count" = "1"', self.validate)

    def test_read_only_checks_use_builtin_token_and_pat_is_write_only(self):
        self.assertIn("GH_TOKEN: ${{ github.token }}", self.validate)
        self.assertNotIn("secrets.GLAFIRA_GITHUB_TOKEN", self.validate)
        self.assertIn("GH_TOKEN: ${{ github.token }}", self.download)
        self.assertIn("GH_TOKEN: ${{ secrets.GLAFIRA_GITHUB_TOKEN }}", self.writer)
        self.assertIn('test -n "$GH_TOKEN"', self.writer)

    def test_exact_head_base_merge_and_artifact_digest_checks_remain(self):
        for value in (
            "RUN_HEAD_SHA", "RUN_HEAD_BRANCH", "RUN_HEAD_REPO",
            "pr_head_sha", "pr_base_sha", "live_base_sha",
            "merge_sha", "parents[0].sha", "parents[1].sha",
            "GLAFIRA-Desktop-Dependency-Lock-Baseline",
            "artifact_digest", "sha256:",
        ):
            self.assertIn(value, self.validate)

    def test_artifact_and_writer_are_guarded_by_explicit_validation_output(self):
        self.assertIn("echo \"skip=false\" >> \"$GITHUB_OUTPUT\"", self.validate)
        self.assertIn("if: ${{ steps.validate.outputs.skip != 'true' }}", self.download)
        self.assertIn("if: ${{ steps.validate.outputs.skip != 'true' }}", self.writer)

    def test_already_promoted_lockfiles_do_not_create_a_noop_commit(self):
        self.assertIn('head_tree="$(git rev-parse "$HEAD_SHA^{tree}")"', self.writer)
        self.assertIn('if [[ "$tree" == "$head_tree" ]]', self.writer)
        self.assertIn("already promoted on the PR head", self.writer)
        self.assertIn("exit 0", self.writer)

    def test_only_exact_lockfiles_are_pushed_to_the_validated_pr_branch(self):
        for value in (
            "apps/mother-desktop/package-lock.json",
            "apps/mother-desktop/src-tauri/Cargo.lock",
            "git push --force-with-lease",
            "refs/heads/$HEAD_REF",
        ):
            self.assertIn(value, self.writer)
        self.assertNotIn("refs/heads/main", self.writer)


if __name__ == "__main__":
    unittest.main()
