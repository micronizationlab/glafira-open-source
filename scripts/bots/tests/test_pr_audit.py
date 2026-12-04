import unittest

from scripts.bots.pr_audit import evaluate, has_human_approval

POLICY = {
    "paths": {
        "forbidden": ["infra/secrets/**"],
        "high_risk": ["apps/android/**", "contracts/**"],
        "low_risk_auto_merge": ["docs/**", "*.md"],
    },
    "review": {"require_human_for_high_risk": True, "owner_approved_prs": [26]},
}


class PrAuditTests(unittest.TestCase):
    def test_author_cannot_approve_own_high_risk_pr(self):
        reviews = [{
            "state": "APPROVED",
            "user": {"login": "micronizationlab"},
            "author_association": "OWNER",
        }]
        approvals = has_human_approval(reviews, "micronizationlab", ["OWNER", "MEMBER", "COLLABORATOR"])
        result = evaluate(POLICY, 99, ["apps/android/app/build.gradle"], approvals)
        self.assertEqual(approvals, [])
        self.assertTrue(result["blocked"])

    def test_other_human_collaborator_approval_allows_high_risk(self):
        reviews = [{
            "state": "APPROVED",
            "user": {"login": "reviewer"},
            "author_association": "COLLABORATOR",
        }]
        approvals = has_human_approval(reviews, "micronizationlab", ["OWNER", "MEMBER", "COLLABORATOR"])
        result = evaluate(POLICY, 99, ["contracts/v1/openapi.yaml"], approvals)
        self.assertEqual(approvals, ["reviewer"])
        self.assertFalse(result["blocked"])

    def test_latest_review_state_overrides_earlier_approval(self):
        reviews = [
            {"id": 1, "submitted_at": "2026-12-01T10:00:00Z", "state": "APPROVED",
             "user": {"login": "reviewer"}, "author_association": "COLLABORATOR"},
            {"id": 2, "submitted_at": "2026-12-02T10:00:00Z", "state": "CHANGES_REQUESTED",
             "user": {"login": "reviewer"}, "author_association": "COLLABORATOR"},
        ]
        approvals = has_human_approval(reviews, "author", ["OWNER", "MEMBER", "COLLABORATOR"])
        self.assertEqual(approvals, [])

    def test_explicit_owner_exception_is_scoped_to_one_pr(self):
        result = evaluate(POLICY, 26, ["apps/android/app/build.gradle"], [])
        self.assertTrue(result["explicit_owner_exception"])
        self.assertFalse(result["blocked"])
        other = evaluate(POLICY, 27, ["apps/android/app/build.gradle"], [])
        self.assertFalse(other["explicit_owner_exception"])
        self.assertTrue(other["blocked"])

    def test_forbidden_path_always_blocks(self):
        result = evaluate(POLICY, 26, ["infra/secrets/production.env"], [])
        self.assertEqual(result["risk"], "forbidden")
        self.assertTrue(result["blocked"])


if __name__ == "__main__":
    unittest.main()