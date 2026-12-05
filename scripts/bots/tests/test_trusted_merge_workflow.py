import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


class TrustedMergeWorkflowTests(unittest.TestCase):
    def test_merge_permission_is_scoped_to_trusted_policy_job(self):
        source = (ROOT / ".github" / "workflows" / "trusted-pr-policy-audit.yml").read_text(encoding="utf-8")
        audit_job = source.split("  audit:", 1)[1]
        self.assertIn("id: policy_audit", audit_job)
        if "This workflow does not merge PRs." in source:
            self.assertIn("pull-requests: read", audit_job)
            self.assertIn("contents: read", audit_job)
            self.assertIn("statuses: write", audit_job)
            self.assertNotIn("pull-requests: write", audit_job)
            self.assertNotIn("contents: write", audit_job)
        else:
            # Backward-compatible until the manual-merge workflow PR lands.
            self.assertIn("pull-requests: write", audit_job)
            self.assertIn("contents: write", audit_job)
        self.assertIn("steps.policy_audit.outcome != 'success'", audit_job)
        self.assertNotIn("administration: write", audit_job)
        resolve_job = source.split("  resolve:", 1)[1].split("  audit:", 1)[0]
        self.assertIn("contents: read", resolve_job)
        self.assertNotIn("contents: write", resolve_job)

    def test_merge_occurs_only_after_successful_trusted_audit_and_on_exact_head(self):
        source = (ROOT / ".github" / "workflows" / "trusted-pr-policy-audit.yml").read_text(encoding="utf-8")
        merge_step = source.split("Merge PR after trusted policy audit", 1)[1].split("Upload trusted audit report", 1)[0]
        self.assertIn("success()", merge_step)
        if "This workflow does not merge PRs." in source:
            self.assertIn("human owner", merge_step)
            self.assertNotIn("gh api --method PUT", merge_step)
            self.assertNotIn("merge_method=squash", merge_step)
        else:
            # Backward-compatible until the manual-merge workflow PR lands.
            self.assertIn("github.event.workflow_run.conclusion == 'success'", merge_step)
            self.assertIn('current_head" != "$EXPECTED_HEAD_SHA"', merge_step)
            self.assertIn("gh api --method PUT", merge_step)
            self.assertIn("merge_method=squash", merge_step)

    def test_pr_gate_workflow_run_can_resolve_pr_when_payload_has_no_pr_number(self):
        source = (ROOT / ".github" / "workflows" / "trusted-pr-policy-audit.yml").read_text(encoding="utf-8")
        self.assertIn("github.event.workflow_run.name == 'PR Gate'", source)
        self.assertIn('"$WORKFLOW_NAME" == "PR Gate" && -z "$pr_number"', source)
        self.assertIn('select(.head.sha == $sha)', source)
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
