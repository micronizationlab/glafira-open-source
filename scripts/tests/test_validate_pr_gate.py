import unittest

from scripts.validate_pr_gate import validate_gate, validate_live_merge_ref


class ValidatePrGateTests(unittest.TestCase):
    def pr(self, head="current-sha", labels=()):
        return {
            "head": {"sha": head},
            "labels": [{"name": label} for label in labels],
        }


    def merge_pr(self, head="h" * 40, base="b" * 40):
        return {
            "head": {"sha": head},
            "base": {"sha": base},
            "labels": [],
        }

    def merge_commit(self, sha="l" * 40, tree="t" * 40, parents=("b" * 40, "h" * 40)):
        return {
            "sha": sha,
            "tree": {"sha": tree},
            "parents": [{"sha": parent} for parent in parents],
        }

    def test_regenerated_merge_sha_is_accepted_for_identical_tree_and_exact_parents(self):
        passed, live_sha, message = validate_live_merge_ref(
            "h" * 40, "b" * 40, "e" * 40, "t" * 40,
            self.merge_pr(), "l" * 40, self.merge_commit(),
        )
        self.assertTrue(passed)
        self.assertEqual(live_sha, "l" * 40)
        self.assertIn("matches the tested tree", message)

    def test_event_merge_sha_is_also_accepted_when_it_is_still_live(self):
        sha = "e" * 40
        commit = self.merge_commit(sha=sha)
        passed, live_sha, _ = validate_live_merge_ref(
            "h" * 40, "b" * 40, sha, "t" * 40,
            self.merge_pr(), sha, commit,
        )
        self.assertTrue(passed)
        self.assertEqual(live_sha, sha)

    def test_changed_head_is_superseded_without_targeting_new_merge_ref(self):
        passed, live_sha, message = validate_live_merge_ref(
            "h" * 40, "b" * 40, "e" * 40, "t" * 40,
            self.merge_pr(head="n" * 40), "l" * 40, self.merge_commit(),
        )
        self.assertTrue(passed)
        self.assertIsNone(live_sha)
        self.assertIn("Superseded PR head", message)

    def test_changed_base_fails_closed(self):
        passed, live_sha, message = validate_live_merge_ref(
            "h" * 40, "b" * 40, "e" * 40, "t" * 40,
            self.merge_pr(base="c" * 40), "l" * 40, self.merge_commit(),
        )
        self.assertFalse(passed)
        self.assertIsNone(live_sha)
        self.assertIn("base changed", message)

    def test_changed_merge_tree_fails_closed(self):
        passed, live_sha, message = validate_live_merge_ref(
            "h" * 40, "b" * 40, "e" * 40, "t" * 40,
            self.merge_pr(), "l" * 40, self.merge_commit(tree="x" * 40),
        )
        self.assertFalse(passed)
        self.assertIsNone(live_sha)
        self.assertIn("tree differs", message)

    def test_wrong_or_duplicate_merge_parents_fail_closed(self):
        for parents in (("b" * 40, "x" * 40), ("b" * 40, "b" * 40)):
            with self.subTest(parents=parents):
                passed, live_sha, message = validate_live_merge_ref(
                    "h" * 40, "b" * 40, "e" * 40, "t" * 40,
                    self.merge_pr(), "l" * 40, self.merge_commit(parents=parents),
                )
                self.assertFalse(passed)
                self.assertIsNone(live_sha)
                self.assertIn("parents", message)

    def test_missing_or_mismatched_live_merge_object_fails_closed(self):
        passed, live_sha, message = validate_live_merge_ref(
            "h" * 40, "b" * 40, "e" * 40, "t" * 40,
            self.merge_pr(), "", self.merge_commit(),
        )
        self.assertFalse(passed)
        self.assertIsNone(live_sha)
        self.assertIn("malformed", message)
        passed, live_sha, message = validate_live_merge_ref(
            "h" * 40, "b" * 40, "e" * 40, "t" * 40,
            self.merge_pr(), "l" * 40, self.merge_commit(sha="z" * 40),
        )
        self.assertFalse(passed)
        self.assertIsNone(live_sha)
        self.assertIn("do not match", message)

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

    def test_fast_ci_skip_passes_when_no_application_component_is_affected(self):
        passed, message = validate_gate(
            "current-sha", self.pr(), "success", "skipped", "skipped",
            run_android=False, run_core_lite=False, run_desktop=False,
        )
        self.assertTrue(passed)
        self.assertIn("no application component is affected", message)

    def test_fast_ci_skip_fails_when_any_component_is_affected(self):
        for flags in (
            {"run_android": True, "run_core_lite": False, "run_desktop": False},
            {"run_android": False, "run_core_lite": True, "run_desktop": False},
            {"run_android": False, "run_core_lite": False, "run_desktop": True},
        ):
            with self.subTest(flags=flags):
                passed, message = validate_gate(
                    "current-sha", self.pr(), "success", "skipped", "skipped", **flags
                )
                self.assertFalse(passed)
                self.assertIn("Fast CI was skipped although changed components require it", message)

    def test_fast_ci_failure_is_not_ignored_for_documentation_only_changes(self):
        passed, message = validate_gate(
            "current-sha", self.pr(), "success", "failure", "skipped",
            run_android=False, run_core_lite=False, run_desktop=False,
        )
        self.assertFalse(passed)
        self.assertIn("Fast CI did not succeed", message)

    def test_fast_ci_skip_does_not_bypass_full_ci_label(self):
        passed, message = validate_gate(
            "current-sha", self.pr(labels=("full-ci",)), "success", "skipped", "skipped",
            run_android=False, run_core_lite=False, run_desktop=False,
        )
        self.assertFalse(passed)
        self.assertIn("requires Full CI", message)


if __name__ == "__main__":
    unittest.main()
