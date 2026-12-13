import unittest

from scripts.bots import publish_required_ci as publisher


class RequiredCiPublisherLogicTests(unittest.TestCase):
    def setUp(self):
        self.repository = publisher.REPOSITORY
        publisher.REPOSITORY = "micronizationlab/glafira-open-source"

    def tearDown(self):
        publisher.REPOSITORY = self.repository

    def run_record(self, run_id=10, attempt=1, pr_number=7, sha="head-sha"):
        return {
            "id": run_id, "run_number": run_id, "run_attempt": attempt,
            "event": "pull_request", "head_sha": sha, "head_branch": "feature",
            "head_repository": {"full_name": "micronizationlab/glafira-open-source"},
            "pull_requests": [{
                "number": pr_number,
                "head": {"sha": sha, "ref": "feature", "repo": {"full_name": "micronizationlab/glafira-open-source"}},
                "base": {"sha": "base-sha", "ref": "main"},
            }],
        }

    def jobs(self):
        return [
            {"name": "detect-changes", "conclusion": "success"},
            {"name": "policy-checks", "conclusion": "success"},
            {"name": "required-ci", "conclusion": "success"},
            {"name": "Fast CI reusable workflow / Core Lite wheel and unit tests", "conclusion": "success"},
            {"name": "Fast CI reusable workflow / Android APK", "conclusion": "skipped"},
            {"name": "Full CI when requested", "conclusion": "skipped"},
        ]

    def test_latest_run_is_selected_by_run_number_and_attempt(self):
        latest = publisher.latest_matching_run(
            [self.run_record(9, 4), self.run_record(10, 1), self.run_record(10, 2)],
            7, "head-sha", "micronizationlab/glafira-open-source", "feature", "base-sha",
        )
        self.assertEqual(latest["id"], 10)
        self.assertEqual(latest["run_attempt"], 2)

    def test_run_requires_exactly_one_complete_pr_identity_record(self):
        run = self.run_record()
        self.assertEqual(publisher.resolve_pr_number_from_run(run), 7)
        for records in (None, [], [{ "number": 7 }, { "number": 7 }]):
            candidate = dict(run)
            candidate["pull_requests"] = records
            self.assertIsNone(publisher.resolve_pr_number_from_run(candidate))
            self.assertFalse(publisher.run_matches_pr(
                candidate, 7, "head-sha",
                "micronizationlab/glafira-open-source", "feature", "base-sha"
            ))

    def test_run_pr_identity_rejects_missing_or_mismatched_base_and_source(self):
        run = self.run_record()
        for field, value in (("sha", "stale-base"), ("ref", "release")):
            candidate = self.run_record()
            candidate["pull_requests"][0]["base"][field] = value
            self.assertFalse(publisher.run_matches_pr(
                candidate, 7, "head-sha",
                "micronizationlab/glafira-open-source", "feature", "base-sha"
            ))
        candidate = self.run_record()
        candidate["pull_requests"][0]["head"]["repo"]["full_name"] = "attacker/fork"
        self.assertFalse(publisher.run_matches_pr(
            candidate, 7, "head-sha",
            "micronizationlab/glafira-open-source", "feature", "base-sha"
        ))

    def test_run_for_another_pr_or_source_repository_is_rejected(self):
        run = self.run_record()
        self.assertFalse(publisher.run_matches_pr(
            run, 8, "head-sha", "micronizationlab/glafira-open-source", "feature", "base-sha"
        ))
        self.assertFalse(publisher.run_matches_pr(
            run, 7, "head-sha", "attacker/fork", "feature", "base-sha"
        ))

    def test_required_jobs_and_skipped_unaffected_fast_jobs_pass(self):
        self.assertEqual(publisher.required_job_failures(self.jobs(), False), [])

    def test_full_ci_label_requires_success(self):
        self.assertTrue(any(
            "Full CI is required" in item
            for item in publisher.required_job_failures(self.jobs(), True)
        ))

    def test_failed_or_missing_required_job_fails_closed(self):
        jobs = self.jobs()
        jobs[1]["conclusion"] = "failure"
        jobs = [job for job in jobs if job["name"] != "required-ci"]
        failures = publisher.required_job_failures(jobs, False)
        self.assertTrue(any("policy-checks" in item for item in failures))
        self.assertTrue(any("required-ci" in item for item in failures))

    def test_missing_fast_ci_records_fails_closed(self):
        jobs = [job for job in self.jobs() if not job["name"].startswith("Fast CI")]
        self.assertTrue(any(
            "no job records" in item
            for item in publisher.required_job_failures(jobs, False)
        ))

    def test_pending_attestation_binds_exact_base_sha_and_run_id(self):
        run_id = 41
        base_sha = "b" * 40
        statuses = [
            {
                "context": "required-ci",
                "state": "pending",
                "description": f"Trusted pending; base={base_sha}",
                "target_url": publisher.target_url(run_id, 1),
                "created_at": "2026-12-13T21:00:00Z",
            },
            {
                "context": "other-check",
                "state": "success",
                "description": "unrelated",
                "target_url": "https://example.invalid",
                "created_at": "2026-12-13T21:01:00Z",
            },
        ]
        self.assertTrue(publisher.pending_attestation_matches(statuses, base_sha, run_id, 1))
        self.assertFalse(publisher.pending_attestation_matches(statuses, "c" * 40, run_id, 1))
        self.assertFalse(publisher.pending_attestation_matches(statuses, base_sha, run_id + 1, 1))
        self.assertFalse(publisher.pending_attestation_matches(statuses, base_sha, run_id, 2))

    def test_newer_required_status_supersedes_pending_attestation(self):
        base_sha = "b" * 40
        run_id = 41
        statuses = [
            {
                "context": "required-ci",
                "state": "success",
                "description": f"Trusted final; base={base_sha}; required jobs passed",
                "target_url": publisher.target_url(run_id, 1),
                "created_at": "2026-12-13T21:02:00Z",
            },
            {
                "context": "required-ci",
                "state": "pending",
                "description": f"Trusted pending; base={base_sha}",
                "target_url": publisher.target_url(run_id, 1),
                "created_at": "2026-12-13T21:00:00Z",
            },
        ]
        self.assertFalse(publisher.pending_attestation_matches(statuses, base_sha, run_id, 1))
        self.assertTrue(publisher.final_status_already_published(statuses, base_sha, run_id, 1))

    def test_pending_publisher_rejects_runs_started_before_pr_event(self):
        event_time = "2026-12-13T21:00:00Z"
        self.assertTrue(publisher.run_started_after_event(
            {"created_at": "2026-12-13T21:00:01Z"}, event_time
        ))
        self.assertFalse(publisher.run_started_after_event(
            {"created_at": "2026-12-13T20:59:59Z"}, event_time
        ))
        self.assertFalse(publisher.run_started_after_event(
            {"created_at": "invalid"}, event_time
        ))

    def test_live_pr_must_match_exact_head_source_and_target(self):
        pr = {
            "state": "open", "merged": False,
            "base": {"ref": "main", "sha": "base"},
            "head": {"sha": "head-sha", "repo": {"full_name": "micronizationlab/glafira-open-source"}},
            "merge_commit_sha": "merge-sha",
        }
        self.assertTrue(publisher.verified_live_pr(
            pr, "head-sha", "micronizationlab/glafira-open-source"
        )[0])
        self.assertFalse(publisher.verified_live_pr(
            pr, "old-sha", "micronizationlab/glafira-open-source"
        )[0])
        self.assertFalse(publisher.verified_live_pr(pr, "head-sha", "attacker/fork")[0])
        pr["base"]["ref"] = "release"
        self.assertFalse(publisher.verified_live_pr(
            pr, "head-sha", "micronizationlab/glafira-open-source"
        )[0])


if __name__ == "__main__":
    unittest.main()
