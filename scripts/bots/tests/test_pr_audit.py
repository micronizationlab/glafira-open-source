import unittest
import json
import tempfile
from datetime import datetime, timezone

from unittest.mock import patch

from scripts.bots.pr_audit import changed_paths_and_patch_lines, evaluate, has_human_approval, has_owner_approval, has_owner_size_exception, publish_commit_status, _safe_markdown_path, verify_merge_commit

POLICY = {
    "paths": {
        "forbidden": ["infra/secrets/**"],
        "high_risk": ["apps/android/**", "contracts/**"],
        "low_risk_auto_merge": ["docs/**", "*.md"],
    },
    "review": {"require_human_for_high_risk": True},
}
HEAD = "a" * 40
NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def review(review_id, state="APPROVED", login="reviewer", account_type="User",
           association="COLLABORATOR", commit_id=HEAD, submitted_at=None):
    return {
        "id": review_id,
        "state": state,
        "user": {"login": login, "type": account_type},
        "author_association": association,
        "commit_id": commit_id,
        "submitted_at": submitted_at or f"2026-12-0{review_id}T10:00:00Z",
    }


def owner_comment(comment_id, body, login="micronizationlab", account_type="User",
                  association="OWNER", created_at=None):
    return {
        "id": comment_id,
        "body": body,
        "user": {"login": login, "type": account_type},
        "author_association": association,
        "created_at": created_at or f"2026-12-0{comment_id}T10:00:00Z",
        "updated_at": created_at or f"2026-12-0{comment_id}T10:00:00Z",
    }


class PrAuditTests(unittest.TestCase):
    def approvals(self, reviews, author="micronizationlab", head=HEAD):
        return has_human_approval(
            reviews, author, ["OWNER", "MEMBER", "COLLABORATOR"],
            ["github-actions[bot]", "dependabot[bot]"], head, now=NOW,
        )

    def test_commit_status_response_without_sha_is_validated_by_state_and_context(self):
        import json
        from unittest.mock import MagicMock

        response = MagicMock()
        response.__enter__().read.return_value = json.dumps({
            "state": "success",
            "context": "trusted-pr-policy-audit",
        }).encode("utf-8")
        with patch("scripts.bots.pr_audit.urlopen", return_value=response) as urlopen:
            publish_commit_status("owner/repo", "token", HEAD, "success", "passed")
        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/statuses/" + HEAD))
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["state"], "success")
        self.assertEqual(payload["context"], "trusted-pr-policy-audit")

    def test_routine_high_risk_pr_does_not_require_owner_or_human_approval(self):
        result = evaluate(POLICY, ["apps/android/app/build.gradle"], [])
        self.assertFalse(result["blocked"])
        self.assertEqual(result["risk"], "high")
        self.assertFalse(result["owner_required"])

    def test_other_human_collaborator_approval_on_current_head_allows_high_risk(self):
        approvals = self.approvals([review(1)])
        result = evaluate(POLICY, ["contracts/v1/openapi.yaml"], approvals)
        self.assertEqual(approvals, ["reviewer"])
        self.assertFalse(result["blocked"])

    def test_bot_account_cannot_satisfy_human_approval(self):
        reviews = [
            review(1, login="reviewer[bot]", account_type="Bot"),
            review(2, login="dependabot[bot]", account_type="Bot"),
        ]
        self.assertEqual(self.approvals(reviews), [])

    def test_missing_pr_author_fails_closed_for_human_approval(self):
        approvals = has_human_approval(
            [review(1)], None, ["OWNER", "MEMBER", "COLLABORATOR"],
            ["github-actions[bot]"], HEAD, now=NOW,
        )
        self.assertEqual(approvals, [])

    def test_unknown_account_type_fails_closed(self):
        self.assertEqual(self.approvals([review(1, account_type=None)]), [])

    def test_owner_approval_for_old_head_does_not_authorize_new_head(self):
        old_sha = "b" * 40
        old_head_comment = owner_comment(1, f"/owner-approve {old_sha}")
        self.assertFalse(has_owner_approval([old_head_comment], "micronizationlab", HEAD, "micronizationlab", now=NOW))
        owner_policy = {
            **POLICY,
            "review": {"owner_required_paths": ["apps/android/**"]},
        }
        self.assertTrue(evaluate(owner_policy, ["apps/android/app/build.gradle"], [], owner_approval=False)["blocked"])

    def test_latest_changes_requested_overrides_approval(self):
        reviews = [
            review(1, state="APPROVED", submitted_at="2026-12-01T10:00:00Z"),
            review(2, state="CHANGES_REQUESTED", submitted_at="2026-12-02T10:00:00Z"),
        ]
        self.assertEqual(self.approvals(reviews), [])

    def test_comment_only_review_does_not_erase_approval(self):
        reviews = [
            review(1, state="APPROVED", submitted_at="2026-12-01T10:00:00Z"),
            review(2, state="COMMENTED", submitted_at="2026-12-02T10:00:00Z"),
        ]
        self.assertEqual(self.approvals(reviews), ["reviewer"])

    def test_dismissed_approval_does_not_authorize(self):
        reviews = [
            review(1, state="APPROVED", submitted_at="2026-12-01T10:00:00Z"),
            review(2, state="DISMISSED", submitted_at="2026-12-02T10:00:00Z"),
        ]
        self.assertEqual(self.approvals(reviews), [])

    def test_repository_owner_can_attest_to_exact_current_head(self):
        comments = [owner_comment(1, f"/owner-approve {HEAD}")]
        self.assertTrue(has_owner_approval(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_repository_owner_can_approve_a_contributor_pr_on_exact_head(self):
        comments = [
            owner_comment(1, f"/owner-approve {HEAD}"),
            owner_comment(2, f"/size-exception {HEAD}"),
        ]
        self.assertTrue(has_owner_approval(comments, "micronizationlab", HEAD, "external-contributor", now=NOW))
        self.assertTrue(has_owner_size_exception(comments, "micronizationlab", HEAD, "external-contributor", now=NOW))
        non_owner = [owner_comment(3, f"/owner-approve {HEAD}", login="reviewer", association="COLLABORATOR")]
        self.assertFalse(has_owner_approval(non_owner, "micronizationlab", HEAD, "external-contributor", now=NOW))

    def test_owner_attestation_for_old_head_does_not_authorize_new_head(self):
        comments = [owner_comment(1, f"/owner-approve {'b' * 40}")]
        self.assertFalse(has_owner_approval(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_owner_can_authorize_size_exception_for_exact_current_head(self):
        comments = [owner_comment(1, f"/size-exception {HEAD}")]
        self.assertTrue(has_owner_size_exception(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))
        self.assertFalse(has_owner_size_exception(comments, "micronizationlab", "b" * 40, "micronizationlab", now=NOW))

    def test_non_owner_bot_or_edited_comment_cannot_authorize_size_exception(self):
        comments = [
            owner_comment(1, f"/size-exception {HEAD}", login="reviewer", association="COLLABORATOR"),
            owner_comment(2, f"/size-exception {HEAD}", account_type="Bot"),
        ]
        self.assertFalse(has_owner_size_exception(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))
        edited = [owner_comment(3, f"/size-exception {HEAD}")]
        edited[0]["updated_at"] = "2026-12-04T11:00:00Z"
        self.assertFalse(has_owner_size_exception(edited, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_size_exception_is_not_expired_for_unchanged_head(self):
        comments = [owner_comment(1, f"/size-exception {HEAD}", created_at="2026-11-01T10:00:00Z")]
        self.assertTrue(has_owner_size_exception(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_organization_owner_association_can_authorize_size_exception(self):
        comments = [owner_comment(1, f"/size-exception {HEAD}", login="human-org-owner")]
        self.assertTrue(has_owner_size_exception(
            comments, "org-slug", HEAD, "human-org-owner", now=NOW,
            pr_author_association="OWNER",
        ))

    def test_organization_owner_can_attest_to_exact_head(self):
        comments = [owner_comment(1, f"/owner-approve {HEAD}", login="human-org-owner")]
        self.assertTrue(has_owner_approval(
            comments, "org-slug", HEAD, "human-org-owner", now=NOW,
            pr_author_association="OWNER",
        ))

    def test_deleted_exception_comment_does_not_leave_authorization(self):
        comments = []
        self.assertFalse(has_owner_size_exception(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_non_owner_or_bot_cannot_issue_owner_attestation(self):
        comments = [
            owner_comment(1, f"/owner-approve {HEAD}", login="reviewer", association="COLLABORATOR"),
            owner_comment(2, f"/owner-approve {HEAD}", account_type="Bot"),
        ]
        self.assertFalse(has_owner_approval(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_forbidden_path_always_blocks(self):
        result = evaluate(POLICY, ["infra/secrets/production.env"], [])
        self.assertEqual(result["risk"], "forbidden")
        self.assertTrue(result["blocked"])

    def test_pr_number_owner_exception_is_rejected_by_policy_loader(self):
        from scripts.bots.common.policy import load_policy
        policy = {
            "version": 1,
            "paths": {"forbidden": [], "high_risk": [], "low_risk_auto_merge": []},
            "review": {"owner_approved_prs": [33]},
            "budgets": {"max_files_changed": 20, "max_patch_lines": 800},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json") as stream:
            json.dump(policy, stream)
            stream.flush()
            with self.assertRaises(ValueError):
                load_policy(stream.name)

    def test_policy_requires_explicit_path_sections(self):
        from scripts.bots.common.policy import load_policy
        policy = {
            "version": 1,
            "paths": {"high_risk": [], "low_risk_auto_merge": []},
            "review": {},
            "budgets": {"max_files_changed": 20, "max_patch_lines": 800},
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".json") as stream:
            json.dump(policy, stream)
            stream.flush()
            with self.assertRaises(ValueError):
                load_policy(stream.name)

    def test_changed_paths_use_nul_delimiters_and_include_rename_endpoints(self):
        names = b"infra/secrets/old\tname\nfile.txt\0docs/new-name.md\0"
        numstat = b"0\t1\tinfra/secrets/old\tname\nfile.txt\0" + b"1\t0\tdocs/new-name.md\0"
        with patch("scripts.bots.pr_audit._git", side_effect=[names, numstat]) as git:
            paths, patch_lines = changed_paths_and_patch_lines(HEAD, "b" * 40)
        self.assertEqual(paths, ["docs/new-name.md", "infra/secrets/old\tname\nfile.txt"])
        self.assertEqual(patch_lines, 2)
        self.assertIn("--no-renames", git.call_args_list[0].args)

    def test_binary_diff_is_rejected_instead_of_counted_as_zero(self):
        names = b"assets/image.png\0"
        numstat = b"-\t-\tassets/image.png\0"
        with patch("scripts.bots.pr_audit._git", side_effect=[names, numstat]):
            with self.assertRaisesRegex(ValueError, "Cannot measure binary"):
                changed_paths_and_patch_lines(HEAD, "b" * 40)

    def test_markdown_path_output_is_inert_hex(self):
        value = _safe_markdown_path("a](/evil)\\n|# heading")
        self.assertRegex(value, r"^[0-9a-f]+$")

    def test_old_head_approval_expires_after_seven_days(self):
        stale = review(1, submitted_at="2026-11-20T10:00:00Z")
        self.assertEqual(self.approvals([stale]), [])

    def test_audit_implementation_paths_are_high_risk(self):
        from scripts.bots.common.policy import classify_risk
        policy = {"paths": {"forbidden": [], "high_risk": ["scripts/bots/**"], "low_risk_auto_merge": ["docs/**"]}}
        self.assertEqual(classify_risk(policy, ["scripts/bots/pr_audit.py"]), "high")

    def test_embedded_double_star_matches_zero_or_many_directories(self):
        from scripts.bots.common.policy import matches_pattern
        self.assertTrue(matches_pattern("app/payment/provider.py", "app/**/payment/**"))
        self.assertTrue(matches_pattern("app/v2/payment/provider.py", "app/**/payment/**"))
        self.assertTrue(matches_pattern("desktop-bridge/credential/token.py", "desktop-bridge/**/credential/**"))

    def test_double_star_directory_glob_preserves_component_boundaries(self):
        from scripts.bots.common.policy import matches_pattern
        self.assertTrue(matches_pattern("secrets/readme.md", "**/secrets/**"))
        self.assertTrue(matches_pattern("docs/secrets/readme.md", "**/secrets/**"))
        self.assertFalse(matches_pattern("docs/applicationsecrets/readme.md", "**/secrets/**"))

    def test_owner_reserved_paths_require_exact_head_owner_approval(self):
        policy = {
            "paths": {"forbidden": [], "high_risk": ["scripts/bots/**"], "low_risk_auto_merge": []},
            "review": {"owner_required_paths": ["scripts/bots/**"]},
        }
        self.assertTrue(evaluate(policy, ["scripts/bots/pr_audit.py"], [])["blocked"])
        approved = evaluate(policy, ["scripts/bots/pr_audit.py"], [], owner_approval=True)
        self.assertFalse(approved["blocked"])
        self.assertTrue(approved["owner_required"])

    def test_edited_owner_attestation_is_rejected(self):
        comments = [owner_comment(1, f"/owner-approve {HEAD}")]
        comments[0]["updated_at"] = "2026-12-04T11:00:00Z"
        self.assertFalse(has_owner_approval(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_new_immutable_owner_grant_is_accepted(self):
        comments = [
            owner_comment(2, f"/owner-approve {HEAD}", created_at="2026-12-02T10:00:00Z"),
        ]
        self.assertTrue(has_owner_approval(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_owner_attestation_does_not_expire_for_unchanged_head(self):
        comments = [owner_comment(1, f"/owner-approve {HEAD}", created_at="2026-11-20T10:00:00Z")]
        self.assertTrue(has_owner_approval(comments, "micronizationlab", HEAD, "micronizationlab", now=NOW))

    def test_merge_commit_must_have_exact_base_and_head_parents(self):
        merge = "c" * 40
        parents = (merge + " " + HEAD + " " + "b" * 40 + "\n").encode()
        with patch("scripts.bots.pr_audit._git", return_value=parents):
            with self.assertRaisesRegex(ValueError, "parents do not match"):
                verify_merge_commit("b" * 40, HEAD, merge)

    def test_merge_commit_accepts_verified_parent_order(self):
        merge = "c" * 40
        parents = (merge + " " + "b" * 40 + " " + HEAD + "\n").encode()
        with patch("scripts.bots.pr_audit._git", return_value=parents):
            verify_merge_commit("b" * 40, HEAD, merge)

    def test_pr_policy_status_is_scoped_to_the_pr_merge_sha(self):
        from pathlib import Path
        source = Path("scripts/bots/pr_audit.py").read_text(encoding="utf-8")
        self.assertIn('"merge_sha": merge_sha', source)
        self.assertIn('repository, token, merge_sha, conclusion', source)
        self.assertNotIn('fetch_all_open_pull_requests(repository, token)', source)

    def test_budget_overrun_is_reported_for_advisory_warning(self):
        from scripts.bots.pr_audit import budget_exceeded
        policy = {"budgets": {"max_files_changed": 1, "max_patch_lines": 2}}
        self.assertTrue(budget_exceeded(policy, ["docs/a.md", "docs/b.md"], 1))
        self.assertTrue(budget_exceeded(policy, ["docs/a.md"], 3))
        self.assertFalse(budget_exceeded(policy, ["docs/a.md"], 2))


if __name__ == "__main__":
    unittest.main()


    def test_external_bot_records_are_filtered_before_policy_inputs(self):
        from scripts.bots.pr_audit import _human_authored_records

        records = [
            review(1, login="reviewer", account_type="User"),
            review(2, login="sourcery-ai[bot]", account_type="Bot"),
            review(3, login="coderabbitai", account_type="Bot"),
            review(4, login="dependabot[bot]", account_type="User"),
        ]
        filtered = _human_authored_records(records)
        self.assertEqual([item["id"] for item in filtered], [1])
        self.assertNotIn(records[1], filtered)
        self.assertNotIn(records[2], filtered)
        self.assertNotIn(records[3], filtered)
