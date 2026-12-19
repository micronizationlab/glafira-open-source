import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class CIHardeningWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workflows = ROOT / ".github" / "workflows"
        cls.fast = (workflows / "fast-ci.yml").read_text(encoding="utf-8")
        cls.android_full = (workflows / "android-build.yml").read_text(encoding="utf-8")
        cls.gate = (workflows / "pr-gate.yml").read_text(encoding="utf-8")
        cls.mother_windows = (workflows / "mother-core-windows.yml").read_text(encoding="utf-8")
        cls.soft = (workflows / "soft-ci.yml").read_text(encoding="utf-8")

    def test_fast_android_uses_committed_metadata_without_regeneration(self):
        self.assertNotIn("actions/cache@", self.fast)
        self.assertIn("test -s apps/android/gradle/verification-metadata.xml", self.fast)
        self.assertIn("test -s apps/android/app/gradle.lockfile", self.fast)
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root apps/android", self.fast)
        self.assertIn("--dependency-verification=strict", self.fast)
        normal_build = self.fast.split("Build debug APK using committed dependency baseline", 1)[1].split(
            "Generate Android Gradle lock and verification candidate", 1
        )[0]
        self.assertNotIn("--write-locks", normal_build)
        self.assertNotIn("--write-verification-metadata", normal_build)
        candidate_build = self.fast.split("Generate Android Gradle lock and verification candidate", 1)[1].split(
            "Write and verify exact Android dependency fingerprint manifest", 1
        )[0]
        self.assertIn("--write-locks --write-verification-metadata sha256", candidate_build)
        self.assertIn('test "$EVENT_NAME" = "workflow_dispatch"', self.fast)
        verify = self.fast.index("Verify reviewed Gradle dependency fingerprints before tests")
        build = self.fast.index("Build debug APK using committed dependency baseline")
        upload = self.fast.index("Upload verified Android dependency baseline for Full CI")
        tests = self.fast.index("Run Android JVM unit tests after dependency verification")
        self.assertLess(verify, build)
        self.assertLess(build, upload)
        self.assertLess(upload, tests)
        self.assertIn("name: GLAFIRA-Android-Gradle-Lock-Baseline", self.fast)
        self.assertIn("retention-days: 90", self.fast)

    def test_full_android_consumes_committed_baseline_and_fails_closed(self):
        self.assertNotIn("actions/download-artifact@", self.android_full)
        self.assertNotIn("Download Fast CI verified Gradle dependency baseline", self.android_full)
        self.assertNotIn("continue-on-error: true", self.android_full)
        candidate = self.android_full.split("Regenerate exact Android lock and verification metadata for the approved SQLite3MC POC", 1)[1].split("Verify committed Android dependency baseline before build", 1)[0]
        normal = self.android_full.split("Regenerate exact Android lock and verification metadata for the approved SQLite3MC POC", 1)[0] + self.android_full.split("Verify committed Android dependency baseline before build", 1)[1]
        self.assertIn("if: inputs.generate_dependency_candidate", candidate)
        self.assertIn("--write-locks --write-verification-metadata sha256", candidate)
        self.assertNotIn("--write-locks", normal)
        self.assertNotIn("--write-verification-metadata", normal)
        self.assertIn("test -s apps/android/gradle/verification-metadata.xml", self.android_full)
        self.assertIn("test -s apps/android/app/gradle.lockfile", self.android_full)
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root apps/android", self.android_full)
        self.assertIn("--dependency-verification=strict", self.android_full)
        verify = self.android_full.index("Verify committed Android dependency baseline before build")
        build = self.android_full.index("Build APKs using committed dependency baseline")
        enforce = self.android_full.index("Enforce reviewed Gradle dependency baseline before tests and publishing")
        tests = self.android_full.index("Run Android JVM unit tests after dependency verification")
        upload = self.android_full.index("Upload verified Gradle dependency lock metadata for review")
        self.assertLess(verify, build)
        self.assertLess(build, enforce)
        self.assertLess(enforce, tests)
        self.assertLess(tests, upload)
        self.assertIn("full-gradle-v1-", self.android_full)
        self.assertIn("apps/android/gradle/verification-metadata.xml", self.android_full)
        self.assertIn("apps/android/app/gradle.lockfile", self.android_full)
        self.assertNotIn("android-baseline", self.android_full)
        self.assertNotIn("available=false", self.android_full)
    def test_desktop_generated_lockfiles_are_not_checked_against_stale_fingerprints(self):
        self.assertNotIn("Verify Desktop dependency fingerprints", self.fast)
        self.assertNotIn("verify_dependency_fingerprints.py --root .", self.fast)
        self.assertNotIn("verify_dependency_fingerprints.py --root .", self.mother_windows)
        self.assertNotIn("verify_dependency_fingerprints.py --root .", self.soft)
        self.assertIn("Install locked frontend dependencies", self.fast)
        self.assertIn("Compile Tauri native application", self.fast)
        self.assertIn("cargo build --manifest-path apps/mother-desktop/src-tauri/Cargo.toml --locked", self.fast)

    def test_core_lite_job_checks_dependencies_and_requires_nonempty_tests(self):
        self.assertIn("python -m pip check", self.fast)
        self.assertIn("python ../../scripts/run_unit_tests.py --core-lite-only", self.fast)
        self.assertIn("run_unit_tests.py --core-lite-only", self.mother_windows)

    def test_live_pr_gate_covers_cancelled_runs_and_stale_reruns(self):
        self.assertIn("github.run_attempt > 1", self.gate)
        self.assertIn("format('rerun-{0}-{1}', github.run_id, github.run_attempt)", self.gate)
        self.assertIn("if: ${{ always() }}", self.gate)
        self.assertIn("pull-requests: read", self.gate)
        self.assertIn("actions: read", self.gate)
        self.assertIn('gh api "repos/${GH_REPO}/pulls/${PR_NUMBER}"', self.gate)
        self.assertIn("actions/workflows/pr-gate.yml/runs", self.gate)
        self.assertIn("--latest-run-id", self.gate)
        self.assertIn("--latest-run-attempt", self.gate)
        self.assertIn("CURRENT_RUN_ATTEMPT: ${{ github.run_attempt }}", self.gate)
        self.assertIn("python scripts/validate_pr_gate.py", self.gate)
        self.assertNotIn("if: ${{ !cancelled() }}", self.gate)

    def test_manual_windows_mode_keeps_regular_rust_tests_blocking(self):
        self.assertIn("Run blocking Rust unit tests for standalone Windows runs", self.mother_windows)
        self.assertIn("if: github.event_name != 'pull_request'", self.mother_windows)
        self.assertIn("--skip packaged_core_process_starts_and_stops_when_artifact_is_provided", self.mother_windows)
        self.assertIn("continue-on-error: ${{ !inputs.strict_checks }}", self.mother_windows)
        self.assertIn("cargo test --manifest-path apps/mother-desktop/src-tauri/Cargo.toml --locked packaged_core_process_starts_and_stops_when_artifact_is_provided", self.mother_windows)

    def test_rust_formatting_stays_out_of_fast_ci(self):
        self.assertNotIn("cargo fmt --manifest-path", self.fast)
        self.assertIn("cargo fmt --manifest-path", self.soft)


if __name__ == "__main__":
    unittest.main()
