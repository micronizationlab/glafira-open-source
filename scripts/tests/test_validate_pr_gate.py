import unittest

from scripts.validate_pr_gate import validate_gate


class ValidatePrGateTests(unittest.TestCase):
    def pr(self, head="current-sha", labels=()):
        return {
            "head": {"sha": head},
            "labels": [{"name": label} for label in labels],
        }

    def test_current_unlabeled_head_requires_policy_and_fast_ci_only(self):
        passed, _ = validate_gate("current-sha", self.pr(), "success", "success", "skipped")
        self.assertTrue(passed)

    def test_live_full_ci_label_requires_successful_full_ci(self):
        passed, message = validate_gate(
            "current-sha", self.pr(labels=("full-ci",)), "success", "success", "skipped"
        )
        self.assertFalse(passed)
        self.assertIn("requires Full CI", message)

    def test_live_label_catches_label_added_after_original_event(self):
        passed, _ = validate_gate(
            "current-sha", self.pr(labels=("full-ci",)), "success", "success", "skipped"
        )
        self.assertFalse(passed)

    def test_removed_full_ci_label_no_longer_requires_old_full_result(self):
        passed, _ = validate_gate(
            "current-sha", self.pr(), "success", "success", "cancelled"
        )
        self.assertTrue(passed)

    def test_superseded_head_does_not_publish_failure_for_current_revision(self):
        passed, message = validate_gate(
            "old-sha", self.pr(head="new-sha"), "cancelled", "cancelled", "skipped"
        )
        self.assertTrue(passed)
        self.assertIn("Superseded PR head", message)

    def test_superseded_same_head_run_fails_closed_instead_of_publishing_success(self):
        passed, message = validate_gate(
            "current-sha", self.pr(), "success", "success", "success",
            latest_run_id="new-run", current_run_id="old-run",
        )
        self.assertFalse(passed)
        self.assertIn("Superseded PR Gate run", message)

    def test_superseded_same_head_run_still_requires_live_full_ci(self):
        passed, message = validate_gate(
            "current-sha", self.pr(labels=("full-ci",)), "success", "success", "skipped",
            latest_run_id="same-run", current_run_id="same-run",
            latest_run_attempt="3", current_run_attempt="2",
        )
        self.assertFalse(passed)
        self.assertIn("Superseded PR Gate run", message)

    def test_superseded_rerun_attempt_cannot_publish_stale_success(self):
        passed, message = validate_gate(
            "current-sha", self.pr(), "success", "success", "success",
            latest_run_id="same-run", current_run_id="same-run",
            latest_run_attempt="3", current_run_attempt="2",
        )
        self.assertFalse(passed)
        self.assertIn("Superseded PR Gate run", message)

    def test_current_head_cancellation_fails_closed(self):
        passed, message = validate_gate(
            "current-sha", self.pr(), "success", "cancelled", "skipped",
            latest_run_id="current-run", current_run_id="current-run",
        )
        self.assertFalse(passed)
        self.assertIn("Fast CI did not succeed", message)

    def test_live_full_ci_success_passes_for_latest_run(self):
        passed, _ = validate_gate(
            "current-sha", self.pr(labels=("full-ci",)), "success", "success", "success",
            latest_run_id="current-run", current_run_id="current-run",
        )
        self.assertTrue(passed)


if __name__ == "__main__":
    unittest.main()
