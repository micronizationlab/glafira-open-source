from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
FAST_CI = ROOT / ".github" / "workflows" / "fast-ci.yml"
PROMOTION = ROOT / ".github" / "workflows" / "android-gradle-lockfile-baseline.yml"


class AndroidGradleLockCandidateWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fast_ci = FAST_CI.read_text(encoding="utf-8")
        cls.promotion = PROMOTION.read_text(encoding="utf-8")

    def test_candidate_mode_is_manual_only_and_bound_to_exact_sha(self):
        self.assertIn("generate_android_dependency_candidate:", self.fast_ci)
        self.assertIn("expected_source_sha:", self.fast_ci)
        self.assertIn('test "$EVENT_NAME" = "workflow_dispatch"', self.fast_ci)
        self.assertIn('test "$EXPECTED_SOURCE_SHA" = "$GITHUB_SHA"', self.fast_ci)
        self.assertIn("if: ${{ inputs.generate_android_dependency_candidate }}", self.fast_ci)
        self.assertNotIn("contents: write", self.fast_ci)

    def test_normal_fast_ci_remains_strict_and_never_writes_locks(self):
        self.assertIn("--dependency-verification=strict :app:assembleDebug", self.fast_ci)
        self.assertIn("if: ${{ !inputs.generate_android_dependency_candidate }}", self.fast_ci)
        self.assertIn("--write-locks --write-verification-metadata sha256", self.fast_ci)
        normal_build = self.fast_ci.split("Build debug APK using committed dependency baseline", 1)[1].split(
            "Generate Android Gradle lock and verification candidate", 1
        )[0]
        self.assertNotIn("--write-locks", normal_build)
        self.assertNotIn("--write-verification-metadata", normal_build)

    def test_candidate_artifact_contains_only_the_three_pinned_files(self):
        candidate_upload = self.fast_ci.split("Upload exact Android dependency candidate", 1)[1].split(
            "Run Android JVM unit tests", 1
        )[0]
        paths = [
            "apps/android/app/gradle.lockfile",
            "apps/android/gradle/verification-metadata.xml",
            "apps/android/gradle/dependency-metadata.sha256",
        ]
        for path in paths:
            self.assertIn(path, candidate_upload)
        self.assertEqual(sum(candidate_upload.count(path) for path in paths), 3)
        self.assertIn("GLAFIRA-Android-Gradle-Lock-Candidate-${{ github.sha }}", candidate_upload)

    def test_candidate_fingerprint_manifest_is_generated_and_verified(self):
        self.assertIn("scripts/write_dependency_fingerprints.py --root apps/android", self.fast_ci)
        self.assertIn(
            "scripts/verify_dependency_fingerprints.py --root apps/android --manifest gradle/dependency-metadata.sha256",
            self.fast_ci,
        )

    def test_promotion_is_manual_only_and_targets_one_maintenance_branch(self):
        event_block = self.promotion.split("on:", 1)[1].split("permissions:", 1)[0]
        self.assertIn("workflow_dispatch:", event_block)
        self.assertNotIn("\n  push:", event_block)
        self.assertNotIn("\n  pull_request:", event_block)
        self.assertIn('test "$INPUT_TARGET_BRANCH" = "maintenance/android-gradle-lockfiles-527"', self.promotion)
        self.assertIn('git push origin "HEAD:${{ steps.target.outputs.branch }}"', self.promotion)
        self.assertNotIn('target_branch="main"', self.promotion)

    def test_promotion_verifies_exact_run_artifact_sha_branch_and_digest(self):
        for value in (
            "source_run_id",
            "source_artifact_name",
            "expected_artifact_id",
            "expected_artifact_digest",
            "expected_source_sha",
            "expected_source_branch",
        ):
            self.assertIn(value, self.promotion)
        for field in ("run_head", "run_branch", "run_status", "artifact_count"):
            self.assertIn('test "$' + field + '"', self.promotion)
        self.assertIn("and .expired == false", self.promotion)

    def test_promotion_compares_all_android_dependency_manifests(self):
        self.assertIn("apps/android/gradle/libs.versions.toml", self.promotion)
        self.assertIn("apps/android/app/build.gradle", self.promotion)
        self.assertIn("apps/android/settings.gradle", self.promotion)

    def test_promotion_rejects_extra_candidate_files_and_non_regular_entries(self):
        self.assertIn('unexpected_entries="$(find "$RUNNER_TEMP/android-gradle-candidate"', self.promotion)
        self.assertIn('actual_files="$(find "$RUNNER_TEMP/android-gradle-candidate" -type f', self.promotion)
        self.assertIn('test "$actual_files" = "$expected_files"', self.promotion)

    def test_promotion_downloads_exact_artifact_id_and_verifies_archive_digest(self):
        self.assertIn('actions/artifacts/$EXPECTED_ARTIFACT_ID/zip', self.promotion)
        self.assertIn('sha256sum --check --status', self.promotion)
        self.assertIn('unzip -q "$candidate_archive"', self.promotion)
        self.assertNotIn('gh run download "$SOURCE_RUN_ID"', self.promotion)

    def test_promotion_verifies_and_stages_exact_three_files(self):
        self.assertIn("--manifest gradle/dependency-metadata.sha256", self.promotion)
        self.assertIn("--expected gradle/verification-metadata.xml", self.promotion)
        self.assertIn("--expected app/gradle.lockfile", self.promotion)
        for path in (
            "apps/android/app/gradle.lockfile",
            "apps/android/gradle/dependency-metadata.sha256",
            "apps/android/gradle/verification-metadata.xml",
        ):
            self.assertIn(path, self.promotion)
        self.assertIn('actual="$(git diff --cached --name-only | sort)"', self.promotion)
        self.assertIn("contents: read", self.promotion)
        self.assertIn("contents: write", self.promotion)


if __name__ == "__main__":
    unittest.main()
