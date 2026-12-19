import unittest
from pathlib import Path

from scripts.run_unit_tests import TEST_GROUPS

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "pr-gate.yml"


class PrGateWorkflowRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WORKFLOW.read_text(encoding="utf-8")

    def test_candidate_validation_uses_unprivileged_pull_request_event(self):
        self.assertIn("pull_request:", self.source)
        self.assertNotIn("pull_request_target:", self.source)
        self.assertIn("permissions:\n  contents: read", self.source)
        self.assertNotIn("secrets.", self.source)

    def test_checkout_does_not_persist_credentials(self):
        self.assertIn("uses: actions/checkout@", self.source)
        self.assertIn("persist-credentials: false", self.source)

    def test_checkout_is_pinned_to_the_triggering_commit_sha(self):
        self.assertIn("ref: ${{ github.sha }}", self.source)
        self.assertNotIn("github.ref }}", self.source.split("with:", 1)[1].split("persist-credentials:", 1)[0])

    def test_concurrency_group_separates_pull_requests_from_manual_runs(self):
        self.assertIn("group: pr-gate-${{ github.event.pull_request.number || format('manual-{0}', github.run_id) }}", self.source)
        self.assertIn("format('manual-{0}', github.run_id)", self.source)
        self.assertIn("cancel-in-progress: true", self.source)
        self.assertIn("types: [opened, synchronize, reopened, ready_for_review, labeled, unlabeled]", self.source)

    def test_required_check_paginates_runs_and_uses_event_run_id_fallback(self):
        self.assertIn("gh api --paginate --slurp", self.source)
        self.assertIn("CURRENT_RUN_ID", self.source)
        self.assertIn('gh api "repos/${GH_REPO}/actions/runs/${CURRENT_RUN_ID}"', self.source)
        self.assertIn("--slurpfile current", self.source)
        self.assertIn("unique_by(.id)", self.source)
        self.assertIn("any(.pull_requests[]?; .number == $pr and .head.sha == $head)", self.source)
        self.assertIn(".head.repo.full_name // empty", self.source)
        self.assertIn(".head_repository.full_name == $head_repo", self.source)
        self.assertIn("RUN_ANDROID", self.source)
        self.assertIn("RUN_CORE_LITE", self.source)
        self.assertIn("RUN_DESKTOP", self.source)
        self.assertIn('--run-android "$RUN_ANDROID"', self.source)

    def test_python_runner_is_required_and_cannot_tolerate_failure(self):
        marker = "      - name: Run Python unit and regression tests"
        self.assertIn(marker, self.source)
        step = self.source.split(marker, 1)[1].split("      - name:", 1)[0]
        self.assertIn("run: python scripts/run_unit_tests.py --exclude-core-lite", step)
        self.assertNotIn("continue-on-error", step)

    def test_design_token_suite_and_all_required_groups_are_explicit(self):
        self.assertIn(("tests", "test_design_token_validation.py"), TEST_GROUPS)
        self.assertIn(("scripts/tests", "test_*.py"), TEST_GROUPS)
        self.assertIn(("scripts/bots/tests", "test_*.py"), TEST_GROUPS)

    def test_static_validators_run_before_python_tests(self):
        commands = (
            "python scripts/validate_architecture_contracts.py",
            "python scripts/check_licenses.py --strict",
            "python scripts/validate_design_tokens.py docs/design/tokens.json",
            "python scripts/verify_wcag_contrast.py docs/design/tokens.json",
        )
        test_step = self.source.index("run: python scripts/run_unit_tests.py")
        for command in commands:
            self.assertIn(command, self.source)
            self.assertLess(self.source.index(command), test_step)

    def test_required_status_targets_live_merge_ref_only_after_tree_and_parent_validation(self):
        self.assertNotIn("EVENT_BASE_SHA", self.source)
        self.assertIn("BASE_REF: ${{ github.event.pull_request.base.ref }}", self.source)
        self.assertIn("EVENT_MERGE_SHA: ${{ github.sha }}", self.source)
        self.assertIn('LIVE_BASE_SHA="$(gh api', self.source)
        self.assertIn('CONFIRMED_BASE_SHA="$(gh api', self.source)
        self.assertIn("git/ref/heads/${BASE_REF}", self.source)
        self.assertIn("-q '.object.sha'", self.source)
        self.assertIn('gh api "repos/${GH_REPO}/git/commits/${EVENT_MERGE_SHA}"', self.source)
        self.assertIn("event-merge-commit.json", self.source)
        self.assertIn("EVENT_PARENT_SHAS=", self.source)
        self.assertIn('LIVE_MERGE_SHA="$(gh api "repos/${GH_REPO}/git/ref/pull/${PR_NUMBER}/merge" -q \'.object.sha\')"', self.source)
        self.assertIn('CONFIRMED_MERGE_SHA="$(gh api "repos/${GH_REPO}/git/ref/pull/${PR_NUMBER}/merge" -q \'.object.sha\')"', self.source)
        self.assertNotIn(".merge_commit_sha // empty", self.source)
        self.assertIn("EXPECTED_PARENT_SHAS=", self.source)
        self.assertIn('git/commits/${LIVE_MERGE_SHA}', self.source)
        self.assertIn('--event-base-sha "$LIVE_BASE_SHA"', self.source)
        self.assertIn('--expected-base-ref "$BASE_REF"', self.source)
        self.assertIn('--event-merge-tree-sha "$EVENT_MERGE_TREE_SHA"', self.source)
        self.assertIn('--live-merge-json "$RUNNER_TEMP/live-merge-commit.json"', self.source)
        self.assertIn('merge_status_sha="${LIVE_MERGE_SHA:-$EVENT_MERGE_SHA}"', self.source)
        self.assertIn('if [[ "${PR_GATE_STATUS_PUBLISHABLE:-false}" != "true" ]]', self.source)

    def test_android_build_and_emulator_tests_are_isolated_in_the_dedicated_poc_job(self):
        # The normal PR Gate remains free of Android build/emulator work.
        # SQLite3MC is intentionally exercised only by its dedicated isolated job.
        pre_poc_jobs = self.source.split("  sqlite3mc-poc:", 1)[0]
        self.assertNotIn("assembleDebug", pre_poc_jobs)
        self.assertNotIn("connectedAndroidTest", pre_poc_jobs)
        self.assertNotIn("emulator", pre_poc_jobs)
        self.assertNotIn("android-smoke:", pre_poc_jobs)
        self.assertNotIn("android-persistence:", pre_poc_jobs)
        poc_job = self.source.split("  sqlite3mc-poc:", 1)[1].split("  full-builds:", 1)[0]
        self.assertIn(":app:assembleDebug", poc_job)
        self.assertIn("connectedDebugAndroidTest", poc_job)
        self.assertNotIn("--write-locks", self.source)
        self.assertNotIn("--write-verification-metadata", self.source)
        self.assertNotIn("androidx-verification-generation-once", self.source)
        self.assertNotIn("android-lock-candidate", self.source)
        self.assertIn("Create and boot API 35 emulator", poc_job)


if __name__ == "__main__":
    unittest.main()
