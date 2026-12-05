import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


class TrustedMergeWorkflowTests(unittest.TestCase):
    def _workflow(self):
        return (ROOT / ".github" / "workflows" / "trusted-pr-policy-audit.yml").read_text(encoding="utf-8")

    def _job_block(self, source, job_name):
        match = re.search(rf"(?ms)^  {re.escape(job_name)}:\\n(.*?)(?=^  [A-Za-z0-9_-]+:\\n|\\Z)", source)
        self.assertIsNotNone(match, f"workflow job {job_name!r} must exist")
        return match.group(1)

    def test_merge_permission_is_scoped_to_trusted_policy_job(self):
        source = self._workflow()
        audit_job = self._job_block(source, "audit")
        self.assertIn("id: policy_audit", audit_job)
        self.assertNotIn("administration: write", audit_job)
        resolve_job = self._job_block(source, "resolve")
        self.assertIn("contents: read", resolve_job)
        self.assertNotIn("contents: write", resolve_job)

        # Transitional compatibility: PR #136 must pass on main before the
        # manual-only workflow PR lands. Once manual-only behavior is present,
        # validate the complete audit job rather than a substring spanning jobs.
        has_merge_operation = "gh api --method PUT" in source or "gh pr merge" in source
        if has_merge_operation:
            self.assertIn("pull-requests: write", audit_job)
            self.assertIn("contents: write", audit_job)
        else:
            self.assertIn("pull-requests: read", audit_job)
            self.assertIn("contents: read", audit_job)
            self.assertIn("statuses: write", audit_job)
            self.assertNotIn("pull-requests: write", audit_job)
            self.assertNotIn("contents: write", audit_job)

        # A write permission alone is not enough: the trusted audit must
        # actually publish a status to the verified merge SHA.
        self.assertRegex(source, r'gh api --method POST "repos/\\$\\{GITHUB_REPOSITORY\\}/statuses/\\$\\{MERGE_SHA\\}"')

    def test_merge_occurs_only_after_successful_trusted_audit_and_on_exact_head(self):
        source = self._workflow()
        has_merge_operation = "gh api --method PUT" in source or "gh pr merge" in source
        if has_merge_operation:
            # Legacy main compatibility, removed after PR #134 lands.
            merge_step = source.split("Merge PR after trusted policy audit", 1)[1].split("Upload trusted audit report", 1)[0]
            self.assertIn("success()", merge_step)
            self.assertIn("github.event.workflow_run.conclusion == 'success'", merge_step)
            self.assertIn('current_head" != "$EXPECTED_HEAD_SHA"', merge_step)
            self.assertIn("gh api --method PUT", merge_step)
            self.assertIn("merge_method=squash", merge_step)
        else:
            # Manual-only mode must reject merge commands anywhere in the
            # workflow, including later steps/jobs and CLI/API alternatives.
            self.assertIn("human owner", source)
            self.assertNotIn("gh api --method PUT", source)
            self.assertNotIn("gh pr merge", source)
            self.assertNotIn("merge_method=squash", source)
            audit_job = self._job_block(source, "audit")
            self.assertNotIn("contents: write", audit_job)
            self.assertNotIn("pull-requests: write", audit_job)

    def test_pr_gate_workflow_run_can_resolve_pr_when_payload_has_no_pr_number(self):
        source = self._workflow()
        self.assertIn("github.event.workflow_run.name == 'PR Gate'", source)
        self.assertIn('"$WORKFLOW_NAME" == "PR Gate" && -z "$pr_number"', source)
        self.assertIn("select(.head.sha == $sha)", source)
        self.assertIn('test "$actual_head" = "$EXPECTED_HEAD_SHA"', source)

    def test_owner_approval_is_limited_to_explicit_reserved_paths(self):
        policy = (ROOT / ".github" / "ai-policy.json").read_text(encoding="utf-8")
        self.assertIn('"owner_required_paths"', policy)
        self.assertNotIn('"require_human_for_high_risk": true', policy.lower())
        evaluator = (ROOT / "scripts" / "bots" / "pr_audit.py").read_text(encoding="utf-8")
        self.assertIn("owner_required_paths", evaluator)
        self.assertIn("exact-head owner approval", evaluator)


if __name__ == "__main__":
    unittest.main()
