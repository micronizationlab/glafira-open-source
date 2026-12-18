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
        self.assertIn(f'test "$INPUT_TARGET_BRANCH" = "{ANDROID_BRANCH}"', workflow)
        self.assertIn('git push origin "HEAD:${{ steps.target.outputs.branch }}"', workflow)
        self.assertNotIn('git push origin "HEAD:main"', workflow)
        self.assertNotIn('target_branch="main"', workflow)

    def test_desktop_promotion_supports_manual_dispatch_and_guarded_maintenance_push(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        event_block = workflow.split("on:\n", 1)[1].split("permissions:\n", 1)[0]
        self.assertIn("workflow_dispatch:", event_block)
        self.assertNotIn("workflow_run:", event_block)
        self.assertIn("push:", event_block)
        self.assertIn(f"- {DESKTOP_BRANCH}", event_block)
        self.assertNotIn("\n  pull_request:", event_block)
        self.assertIn('EVENT_REF" = "refs/heads/main"', workflow)
        self.assertIn(f'EVENT_REF" = "refs/heads/{DESKTOP_BRANCH}"', workflow)
        self.assertIn("[promote-desktop-lockfiles]", workflow)
        self.assertIn("[dry-run-desktop-lockfile-promotion]", workflow)

    def test_promotions_checkout_and_push_only_the_validated_branch(self):
        android = (ROOT / ANDROID).read_text(encoding="utf-8")
        self.assertIn("ref: ${{ steps.target.outputs.branch }}", android)
        self.assertIn('git push origin "HEAD:${{ steps.target.outputs.branch }}"', android)
        self.assertNotIn('git push origin "HEAD:main"', android)
        desktop = (ROOT / DESKTOP).read_text(encoding="utf-8")
        self.assertIn("ref: maintenance/desktop-lockfiles-513", desktop)
        self.assertIn("git push origin HEAD:maintenance/desktop-lockfiles-513", desktop)
        self.assertNotIn("\ngit push origin HEAD:main\n", desktop)

    def test_android_promotion_stages_exact_three_expected_files(self):
        workflow = (ROOT / ANDROID).read_text(encoding="utf-8")
        expected = (
            "apps/android/app/gradle.lockfile",
            "apps/android/gradle/dependency-metadata.sha256",
            "apps/android/gradle/verification-metadata.xml",
        )
        for path in expected:
            self.assertIn(path, workflow)
        self.assertIn("git diff --cached --name-only | sort", workflow)
        self.assertIn("git commit -s", workflow)
        self.assertIn('test "$actual" = "$expected"', workflow)

    def test_desktop_promotion_stages_exact_two_expected_files(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        for path in (
            "apps/mother-desktop/package-lock.json",
            "apps/mother-desktop/src-tauri/Cargo.lock",
        ):
            self.assertIn(path, workflow)
        self.assertIn("git diff --cached --name-only", workflow)
        self.assertIn("git commit -s", workflow)

    def test_desktop_source_run_artifact_digest_and_manifest_identity_are_verified(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        for value in (
            "source_run_id", "artifact_id", "artifact_digest", "source_sha",
            "source_branch", "50110337649", "17140884919",
            "259b71887491c69e0b33cbb502f42d2978c194bf4831caaf3d74d19d8f3fd124",
            "b0f1cd9e3547013fce943cdd22a903a816c60ffb",
            "maintenance/desktop-lockfiles-513",
            "GLAFIRA-Desktop-Dependency-Lock-Baseline",
            "apps/mother-desktop/package.json",
            "apps/mother-desktop/src-tauri/Cargo.toml",
            ".expired == false",
        ):
            self.assertIn(value, workflow)

    def test_desktop_promotion_is_not_gated_by_post_promotion_statuses(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        self.assertNotIn("required-ci", workflow)
        self.assertNotIn("trusted-pr-policy-audit", workflow)

    def test_existing_lockfiles_are_never_implicitly_replaced(self):
        workflow = (ROOT / DESKTOP).read_text(encoding="utf-8")
        self.assertIn("Refusing to overwrite existing lockfile", workflow)
        self.assertIn("test ! -e apps/mother-desktop/package-lock.json", workflow)
        self.assertIn("test ! -e apps/mother-desktop/src-tauri/Cargo.lock", workflow)


if __name__ == "__main__":
    unittest.main()
