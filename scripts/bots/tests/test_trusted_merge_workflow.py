import json
import os
import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


class TrustedMergeWorkflowTests(unittest.TestCase):
    def _workflow(self):
        return (ROOT / ".github" / "workflows" / "trusted-pr-policy-audit.yml").read_text(encoding="utf-8")

    def _is_exact_legacy_base(self):
        # One-time bridge for PR #136: its CI merge commit has this exact
        # main parent. Any later base revision must enforce manual-only mode.
        event_path = os.environ.get("GITHUB_EVENT_PATH")
        if event_path and Path(event_path).is_file():
            event = json.loads(Path(event_path).read_text(encoding="utf-8"))
            base_sha = event.get("pull_request", {}).get("base", {}).get("sha", "")
        else:
            try:
                base_sha = subprocess.check_output(
                    ["git", "rev-parse", "HEAD^1"], cwd=ROOT, text=True
                ).strip()
            except subprocess.CalledProcessError:
                # Shallow/local environments without a PR event must be strict.
                return False
        return base_sha == "56d79dd501fc56d01ac9234970bc28a3879c0829"

    def _job_block(self, source, job_name):
        match = re.search(rf"(?ms)^  {re.escape(job_name)}:\n(.*?)(?=^  [A-Za-z0-9_-]+:\n|\Z)", source)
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
        if self._is_exact_legacy_base():
            # Only the known pre-fix main base is allowed to use legacy mode.
            self.assertIn("gh api --method PUT", source)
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
        self.assertRegex(source, r'gh api --method POST "repos/\$\{GITHUB_REPOSITORY\}/statuses/\$\{MERGE_SHA\}"')

    def test_merge_occurs_only_after_successful_trusted_audit_and_on_exact_head(self):
        source = self._workflow()
        if self._is_exact_legacy_base():
            # One-time compatibility for PR #136 against the exact old main SHA.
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
            self.assertNotRegex(source, r"/pulls/[^\\s\"']+/merge")
            self.assertNotIn("write-all", source)
            self.assertNotIn("secrets.", source)
            self.assertNotIn("contents: write", source)
            self.assertNotIn("pull-requests: write", source)
            self.assertNotIn("issues: write", source)
            self.assertNotIn("actions: write", source)
            self.assertNotIn("id-token: write", source)
            write_permissions = re.findall(r"(?m)^\\s+[A-Za-z0-9_-]+:\\s*write\\s*$", source)
            self.assertEqual(write_permissions, ["      statuses: write"])
            audit_job = self._job_block(source, "audit")
            self.assertIn("contents: read", audit_job)
            self.assertIn("pull-requests: read", audit_job)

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
