from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
ANDROID = ".github/workflows/android-gradle-lockfile-baseline.yml"
DESKTOP = ".github/workflows/desktop-lockfile-baseline.yml"
ANDROID_BRANCH = "maintenance/android-gradle-lockfiles-527"
DESKTOP_BRANCH = "maintenance/desktop-lockfiles-513"


class LockfilePromotionWorkflowTests(unittest.TestCase):
    def test_android_promotion_is_manual_only_and_targets_exact_maintenance_branch(self):
        workflow = (ROOT / ANDROID).read_text(encoding="utf-8")
        event_block = workflow.split("on:", 1)[1].split("permissions:", 1)[0]
        self.assertIn("workflow_dispatch:", event_block)
        self.assertNotIn("\n  push:", event_block)
        self.assertNotIn("\n  pull_request:", event_block)
        self.assertIn(
            f'test "$INPUT_TARGET_BRANCH" = "{ANDROID_BRANCH}"',
            workflow,
        )
        self.assertIn('git push origin "HEAD:${{ steps.target.outputs.branch }}"', workflow)
        self.assertNotIn('git push origin "HEAD:main"', workflow)
        self.assertNotIn('target_branch="main"', workflow)

    def test_desktop_promotion_pr_trigger_remains_limited_to_its_maintenance_branch(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        event_block = workflow.split("on:", 1)[1].split("permissions:", 1)[0]
        validation = workflow.split("  validate-promotion:", 1)[1].split("  promote-lockfiles:", 1)[0]
        self.assertIn("pull_request:", event_block)
        self.assertIn("types: [opened, synchronize, reopened]", workflow)
        self.assertIn("branches:\n      - main", workflow)
        self.assertIn("paths:", event_block)
        self.assertIn(".autonomy/tasks/active/desktop-lockfile-promotion-recovery-632.json", event_block)
        self.assertIn("apps/mother-desktop/package-lock.json", event_block)
        self.assertIn("apps/mother-desktop/src-tauri/Cargo.lock", event_block)
        self.assertNotIn("    if:", validation)
        self.assertIn("EVENT_HEAD_REPO: ${{ github.event.pull_request.head.repo.full_name }}", workflow)
        self.assertIn("EVENT_HEAD_BRANCH: ${{ github.event.pull_request.head.ref }}", workflow)
        self.assertIn("EVENT_BASE_BRANCH: ${{ github.event.pull_request.base.ref }}", workflow)
        self.assertIn('if [[ "$EVENT_HEAD_REPO" != "$GITHUB_REPOSITORY"', validation)
        self.assertIn('"$EVENT_BASE_BRANCH" != "main"', validation)
        self.assertIn('target_branch="$EVENT_HEAD_BRANCH"', workflow)
        self.assertIn(f'[[ "$target_branch" == "{DESKTOP_BRANCH}" ]]', workflow)

    def test_desktop_promotion_has_trusted_workflow_run_fallback(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        self.assertIn("workflow_run:", workflow)
        self.assertIn('workflows: ["PR Gate", "Trusted PR Policy Audit"]', workflow)
        self.assertIn("types: [completed]", workflow)
        self.assertIn("RUN_WORKFLOW_ID: ${{ github.event.workflow_run.workflow_id }}", workflow)
        self.assertIn('[[ "$RUN_WORKFLOW_ID" == "440250196" ]]', workflow)
        self.assertIn('[[ "$RUN_WORKFLOW_ID" == "440387559" ]]', workflow)
        self.assertIn('"$RUN_HEAD_SHA" != "$pr_head_sha"', workflow)
        self.assertIn('select(.context == "required-ci")', workflow)
        self.assertIn('select(.context == "trusted-pr-policy-audit")', workflow)
        self.assertIn('repo_owner="${GITHUB_REPOSITORY%%/*}"', workflow)
        self.assertIn('-f head="$repo_owner:$target_branch"', workflow)
        self.assertIn("promotion_ready=true", workflow)
        self.assertIn("promotion_ready=false", workflow)
        self.assertIn("pull-requests: read", workflow)
        self.assertIn("statuses: read", workflow)
        self.assertIn("ref: ${{ steps.target.outputs.branch }}", workflow)
        self.assertIn('test "$(git rev-parse HEAD)" =', workflow)
        self.assertNotIn("pull_request_target:", workflow)

    def test_promotions_checkout_and_push_only_the_validated_branch(self):
        for relative_path, branch in ((ANDROID, ANDROID_BRANCH), (DESKTOP, DESKTOP_BRANCH)):
            with self.subTest(workflow=relative_path):
                workflow = (ROOT / relative_path).read_text(encoding="utf-8")
                self.assertIn("ref: ${{ steps.target.outputs.branch }}", workflow)
                self.assertIn('git push origin "HEAD:${{ steps.target.outputs.branch }}"', workflow)
                self.assertNotIn('git push origin "HEAD:main"', workflow)
                self.assertNotIn('target_branch="main"', workflow)
                self.assertIn(f'"{branch}"', workflow)

    def test_android_promotion_stages_exact_three_expected_files(self):
        workflow = (ROOT / ANDROID).read_text(encoding="utf-8")
        expected = (
            "apps/android/app/gradle.lockfile",
            "apps/android/gradle/dependency-metadata.sha256",
            "apps/android/gradle/verification-metadata.xml",
        )
        for path in expected:
            self.assertIn(path, workflow)
        self.assertIn('git diff --cached --name-only | sort', workflow)
        self.assertIn('git commit -s', workflow)
        self.assertIn('test "$actual" = "$expected"', workflow)

    def test_desktop_promotion_stages_exact_two_expected_files(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        expected = (
            "apps/mother-desktop/package-lock.json",
            "apps/mother-desktop/src-tauri/Cargo.lock",
        )
        for path in expected:
            self.assertIn(path, workflow)
        self.assertIn('git diff --cached --name-only | sort', workflow)
        self.assertIn('git commit -s', workflow)

    def test_android_source_artifact_and_manifest_identity_are_explicit_inputs(self):
        workflow = (ROOT / ANDROID).read_text(encoding="utf-8")
        for value in (
            "source_run_id",
            "source_artifact_name",
            "expected_artifact_id",
            "expected_artifact_digest",
            "expected_source_sha",
            "expected_source_branch",
        ):
            self.assertIn(value, workflow)
        self.assertIn('test "$run_head" = "$EXPECTED_SOURCE_SHA"', workflow)
        self.assertIn('test "$run_branch" = "$EXPECTED_SOURCE_BRANCH"', workflow)
        self.assertIn('test "$run_status" = "success"', workflow)
        self.assertIn("and .expired == false", workflow)
        self.assertIn("git show \"$EXPECTED_SOURCE_SHA:$path\"", workflow)
        self.assertIn("apps/android/gradle/wrapper/gradle-wrapper.properties", workflow)
        self.assertIn("apps/android/gradle/libs.versions.toml", workflow)
        self.assertIn("origin/main:scripts/verify_dependency_fingerprints.py", workflow)

    def test_desktop_source_artifact_and_manifest_identity_remain_pinned(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        self.assertIn('source_artifact_id="16726661291"', workflow)
        self.assertIn('expected_artifact_digest="sha256:b6a40c5e4c381f980340a26d682944d3968278aff7fdad3d6b293035f287ef19"', workflow)
        self.assertIn('git show "$expected_source_sha:apps/mother-desktop/package.json"', workflow)
        self.assertIn('git show "$expected_source_sha:apps/mother-desktop/src-tauri/Cargo.toml"', workflow)

    def test_replacement_is_explicit_for_both_promotion_paths(self):
        android = (ROOT / ANDROID).read_text(encoding="utf-8")
        self.assertIn("replace_existing:", android)
        self.assertIn("REPLACE_EXISTING", android)
        self.assertIn("explicit replacement is required", android)
        self.assertNotIn("github.event_name == 'pull_request'", android)

        desktop = (ROOT / DESKTOP).read_text(encoding="utf-8")
        self.assertIn("REPLACE_EXISTING", desktop)
        self.assertIn("workflow_dispatch", desktop)
        self.assertIn("refusing", desktop)
        self.assertIn("replacement", desktop)


if __name__ == "__main__":
    unittest.main()
