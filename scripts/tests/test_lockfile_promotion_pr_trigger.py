from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
CASES = (
    (
        ".github/workflows/android-gradle-lockfile-baseline.yml",
        "maintenance/android-gradle-lockfiles-527",
        "apps/android/app/gradle.lockfile",
        "apps/android/gradle/verification-metadata.xml",
    ),
    (
        ".github/workflows/desktop-lockfile-baseline.yml",
        "maintenance/desktop-lockfiles-513",
        "apps/mother-desktop/package-lock.json",
        "apps/mother-desktop/src-tauri/Cargo.lock",
    ),
)


class LockfilePromotionPullRequestTests(unittest.TestCase):
    def test_pull_request_trigger_is_limited_to_main_base_and_exact_head_branch(self):
        for relative_path, branch, _, _ in CASES:
            with self.subTest(workflow=relative_path):
                workflow = (ROOT / relative_path).read_text(encoding="utf-8")
                self.assertIn("pull_request:", workflow)
                self.assertIn("types: [opened, synchronize, reopened]", workflow)
                self.assertIn("branches:\n      - main", workflow)
                self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", workflow)
                self.assertIn(f"github.event.pull_request.head.ref == '{branch}'", workflow)
                self.assertIn("github.event.pull_request.base.ref == 'main'", workflow)
                self.assertIn('test "$EVENT_HEAD_REPO" = "$GITHUB_REPOSITORY"', workflow)
                self.assertIn('test "$EVENT_BASE_BRANCH" = "main"', workflow)
                self.assertIn('target_branch="$EVENT_HEAD_BRANCH"', workflow)
                self.assertIn(f'[[ "$target_branch" == "{branch}" ]]', workflow)

    def test_promotion_checks_out_and_pushes_only_the_validated_head_branch(self):
        for relative_path, branch, _, _ in CASES:
            with self.subTest(workflow=relative_path):
                workflow = (ROOT / relative_path).read_text(encoding="utf-8")
                self.assertIn("ref: ${{ steps.target.outputs.branch }}", workflow)
                self.assertIn('git push origin "HEAD:${{ steps.target.outputs.branch }}"', workflow)
                self.assertNotIn('git push origin "HEAD:main"', workflow)
                self.assertNotIn('target_branch="main"', workflow)
                self.assertIn(f'"{branch}"', workflow)

    def test_each_workflow_stages_only_its_two_expected_lockfiles(self):
        for relative_path, _, first, second in CASES:
            with self.subTest(workflow=relative_path):
                workflow = (ROOT / relative_path).read_text(encoding="utf-8")
                self.assertIn(first, workflow)
                self.assertIn(second, workflow)
                self.assertIn('git diff --cached --name-only | sort', workflow)
                self.assertIn('git commit -s', workflow)

    def test_source_artifact_and_manifest_identity_are_pinned(self):
        android = (ROOT / CASES[0][0]).read_text(encoding="utf-8")
        self.assertIn('source_artifact_id="16725936870"', android)
        self.assertIn('expected_artifact_digest="sha256:030be399ef19634c335883b92407e624d849d6f88f9210e687ef9c3823b10d03"', android)
        self.assertIn("git show \"$EXPECTED_SOURCE_SHA:$path\"", android)
        self.assertIn("apps/android/gradle/wrapper/gradle-wrapper.properties", android)
        self.assertIn("origin/main:scripts/verify_dependency_fingerprints.py", android)

        desktop = (ROOT / CASES[1][0]).read_text(encoding="utf-8")
        self.assertIn('source_artifact_id="16726661291"', desktop)
        self.assertIn('expected_artifact_digest="sha256:b6a40c5e4c381f980340a26d682944d3968278aff7fdad3d6b293035f287ef19"', desktop)
        self.assertIn('git show "$expected_source_sha:apps/mother-desktop/package.json"', desktop)
        self.assertIn('git show "$expected_source_sha:apps/mother-desktop/src-tauri/Cargo.toml"', desktop)

    def test_pull_request_promotion_cannot_replace_existing_baseline_implicitly(self):
        for relative_path, _, _, _ in CASES:
            with self.subTest(workflow=relative_path):
                workflow = (ROOT / relative_path).read_text(encoding="utf-8")
                self.assertIn("REPLACE_EXISTING", workflow)
                self.assertIn("github.event_name == 'pull_request'", workflow)
                self.assertIn("refusing", workflow)
                self.assertIn("replacement", workflow)


if __name__ == "__main__":
    unittest.main()
