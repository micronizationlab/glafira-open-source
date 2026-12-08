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

    def test_fast_android_metadata_generation_is_not_cache_dependent(self):
        self.assertNotIn("actions/cache@", self.fast)
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root apps/android", self.fast)
        self.assertIn("Upload generated Android dependency baseline for Full CI", self.fast)
        self.assertIn("name: GLAFIRA-Android-Gradle-Lock-Baseline", self.fast)
        self.assertIn("retention-days: 90", self.fast)

    def test_full_android_consumes_baseline_and_recovers_after_artifact_expiry(self):
        self.assertIn("actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093", self.android_full)
        self.assertIn("continue-on-error: true", self.android_full)
        self.assertIn("id: download-fast-baseline", self.android_full)
        self.assertIn("id: android-baseline", self.android_full)
        self.assertIn("steps.android-baseline.outputs.available == 'true'", self.android_full)
        self.assertIn("steps.android-baseline.outputs.available != 'true'", self.android_full)
        self.assertIn("full-gradle-v1-", self.android_full)
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root apps/android", self.android_full)

    def test_desktop_fingerprints_are_verified_before_locked_builds(self):
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root .", self.fast)
        verify_at = self.fast.index("Verify Desktop dependency fingerprints")
        install_at = self.fast.index("Install locked frontend dependencies")
        compile_at = self.fast.index("Compile Tauri native application")
        self.assertLess(verify_at, install_at)
        self.assertLess(verify_at, compile_at)
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root .", self.mother_windows)
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root .", self.soft)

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
