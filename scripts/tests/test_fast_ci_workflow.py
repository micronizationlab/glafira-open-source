import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FAST = ROOT / ".github" / "workflows" / "fast-ci.yml"
FULL = ROOT / ".github" / "workflows" / "full-ci.yml"
GATE = ROOT / ".github" / "workflows" / "pr-gate.yml"
SOFT = ROOT / ".github" / "workflows" / "soft-ci.yml"
ANDROID_FULL = ROOT / ".github" / "workflows" / "android-build.yml"


class FastCiWorkflowRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fast = FAST.read_text(encoding="utf-8")
        cls.full = FULL.read_text(encoding="utf-8")
        cls.gate = GATE.read_text(encoding="utf-8")
        cls.soft = SOFT.read_text(encoding="utf-8")
        cls.android_full = ANDROID_FULL.read_text(encoding="utf-8")

    def test_android_dependencies_are_verified_before_jvm_tests_and_artifacts(self):
        self.assertIn("--write-locks --write-verification-metadata sha256 :app:assembleDebug :app:assembleDebugAndroidTest", self.fast)
        self.assertIn(":app:testDebugUnitTest", self.fast)
        self.assertIn(":app:testDebugUnitTest", self.android_full)
        verify_fast = self.fast.index("Verify reviewed Gradle dependency fingerprints before tests")
        test_fast = self.fast.index("Run Android JVM unit tests after dependency verification")
        upload_fast = self.fast.index("Upload verified Android dependency baseline for Full CI")
        self.assertLess(verify_fast, upload_fast)
        self.assertLess(verify_fast, test_fast)
        self.assertIn("python scripts/verify_dependency_fingerprints.py --root apps/android", self.fast)
        self.assertNotIn("--write-verification-metadata sha256 :app:testDebugUnitTest", self.fast)
        self.assertNotIn("--write-verification-metadata sha256 :app:testDebugUnitTest", self.android_full)
        verify_full = self.android_full.index("Enforce reviewed Gradle dependency baseline before tests and publishing")
        test_full = self.android_full.index("Run Android JVM unit tests after dependency verification")
        upload_full = self.android_full.index("Upload verified Gradle dependency lock metadata for review")
        self.assertLess(verify_full, test_full)
        self.assertLess(verify_full, upload_full)
        self.assertNotIn("if: always()", self.android_full[upload_full:])
        self.assertIn("Restore Full CI Gradle dependency cache", self.android_full)
        self.assertIn("Download Fast CI verified Gradle dependency baseline", self.android_full)
        self.assertIn("actions/download-artifact@37930b1c2abaa49bbe596cd826c3c89aef350131", self.android_full)
        self.assertIn("name: GLAFIRA-Android-Gradle-Lock-Baseline", self.android_full)
        self.assertIn("if: github.event_name == 'pull_request'", self.android_full)
        self.assertIn("if: github.event_name != 'pull_request'", self.android_full)
        self.assertIn("Build APKs using Fast CI verified dependency baseline", self.android_full)
        self.assertNotIn("actions/cache@", self.fast)
        self.assertNotIn("Cache Gradle", self.fast)
        self.assertIn("full-gradle-v1-", self.android_full)
        self.assertNotIn("restore-keys: full-gradle-", self.android_full)

    def test_desktop_owner_auth_tests_are_blocking_in_fast_ci(self):
        self.assertIn("Run Desktop owner-auth and regression tests", self.fast)
        self.assertIn("run: npm test", self.fast)

    def test_core_lite_fast_build_uses_hash_locked_requirements_and_backend(self):
        self.assertIn("--require-hashes -r requirements.lock", self.fast)
        self.assertIn("--no-build-isolation --no-deps -e .", self.fast)
        self.assertIn("--no-build-isolation --wheel-dir dist .", self.fast)
        self.assertIn("shell: pwsh", self.fast)
        self.assertIn("if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }", self.fast)

    def test_desktop_generated_lockfiles_are_used_without_stale_fingerprints(self):
        self.assertFalse((ROOT / "apps" / "mother-desktop" / "dependency-locks.sha256").exists())
        self.assertNotIn("Verify Desktop dependency fingerprints", self.fast)
        desktop_workflow = self.fast.split("  tauri-native-build:", 1)[1]
        self.assertNotIn("verify_dependency_fingerprints.py", desktop_workflow)
        self.assertIn("cargo build --manifest-path apps/mother-desktop/src-tauri/Cargo.toml --locked", self.fast)
        self.assertIn("npm ci --no-audit --no-fund", self.fast)

    def test_desktop_lockfile_artifacts_upload_without_fingerprint_gate(self):
        marker = "Upload generated Desktop dependency lockfiles for review"
        self.assertIn(marker, self.fast)
        step = self.fast.split(marker, 1)[1].split("      - name:", 1)[0]
        self.assertIn("if: always()", step)
        self.assertNotIn("verify-desktop-dependency-fingerprints", step)
        self.assertIn("apps/mother-desktop/package-lock.json", step)
        self.assertIn("apps/mother-desktop/src-tauri/Cargo.lock", step)
        self.assertIn("if-no-files-found: ignore", step)

    def test_non_lifecycle_rust_unit_tests_are_blocking(self):
        self.assertIn("Run blocking Rust unit tests", self.fast)
        self.assertIn("--skip packaged_core_process_starts_and_stops_when_artifact_is_provided", self.fast)
        self.assertNotIn("continue-on-error", self.fast)

    def test_advisory_checks_are_outside_fast_ci_dependency_chain(self):
        self.assertNotIn("cargo fmt --check", self.fast)
        self.assertNotIn("npm run typecheck", self.fast)
        self.assertIn("cargo fmt --manifest-path", self.soft)
        self.assertIn("npm run typecheck", self.soft)

    def test_full_ci_supports_dispatch_and_reusable_call(self):
        self.assertIn("workflow_call:", self.full)
        self.assertIn("workflow_dispatch:", self.full)
        self.assertIn("branches: [main]", self.full)

    def test_full_ci_label_is_a_required_pr_gate_dependency(self):
        self.assertIn("types: [opened, synchronize, reopened, ready_for_review, labeled, unlabeled]", self.gate)
        self.assertIn("uses: ./.github/workflows/full-ci.yml", self.gate)
        self.assertIn("needs: [detect-changes, policy-checks, fast-builds, full-builds, required-ci-pending]", self.gate)
        self.assertIn("required-ci-pending:", self.gate)
        self.assertIn("assert_latest_run()", self.gate)
        self.assertIn("CURRENT_RUN_ATTEMPT", self.gate)
        self.assertIn("'.merged // false'", self.gate)
        self.assertIn("A newer PR Gate run is validating this merge ref", self.gate)
        self.assertIn("needs: detect-changes", self.gate)
        self.assertIn("run_android: ${{ needs.detect-changes.outputs.run_android == 'true' }}", self.gate)
        self.assertIn("run_core_lite: ${{ needs.detect-changes.outputs.run_core_lite == 'true' }}", self.gate)
        self.assertIn("run_desktop: ${{ needs.detect-changes.outputs.run_desktop == 'true' }}", self.gate)
        self.assertIn("if: ${{ inputs.run_android }}", self.fast)
        self.assertIn("if: ${{ inputs.run_core_lite }}", self.fast)
        self.assertIn("if: ${{ inputs.run_desktop }}", self.fast)
        self.assertIn('"apps/mother-desktop/**"', self.soft)
        self.assertIn('".github/workflows/**"', self.soft)
        self.assertIn("needs: [detect-changes, fast-builds]", self.gate)
        self.assertIn("always() && needs.detect-changes.result == 'success'", self.gate)
        self.assertIn('actions/runs/${CURRENT_RUN_ID}', self.gate)
        self.assertIn("--slurpfile current", self.gate)
        self.assertIn("--run-android \"$RUN_ANDROID\"", self.gate)
        self.assertIn("--run-core-lite \"$RUN_CORE_LITE\"", self.gate)
        self.assertIn("--run-desktop \"$RUN_DESKTOP\"", self.gate)
        self.assertIn("FULL_RESULT: ${{ needs.full-builds.result }}", self.gate)
        self.assertIn("if: ${{ always() }}", self.gate)
        self.assertIn("unlabeled", self.gate)
        self.assertIn("group: pr-gate-${{ github.event.pull_request.number || format('manual-{0}', github.run_id) }}", self.gate)
        self.assertIn("group: fast-ci-${{ github.run_id }}-${{ github.run_attempt }}", self.fast)
        self.assertIn("cancel-in-progress: false", self.fast)
        self.assertIn("group: full-ci-${{ github.run_id }}-${{ github.run_attempt }}", self.full)
        self.assertIn("!cancelled() && steps.install-frontend-dependencies.outcome == 'success'", self.soft)


if __name__ == "__main__":
    unittest.main()
