import unittest

from scripts.bots.common.policy import classify_risk, validate_changed_files

POLICY = {
    "budgets": {"max_files_changed": 3, "max_patch_lines": 10},
    "paths": {
        "forbidden": ["infra/secrets/**", ".github/workflows/deploy-production.yml", "**/*.pem"],
        "high_risk": ["contracts/**", "src/security/**", "docs/economy/**", "**/*token*", "**/*ledger*", "**/*entitlement*"],
        "low_risk_auto_merge": ["docs/**", "*.md"],
    },
}


class PolicyTests(unittest.TestCase):
    def test_forbidden_overrides_all_other_rules(self):
        self.assertEqual(classify_risk(POLICY, ["docs/readme.md", "infra/secrets/a.yml"]), "forbidden")

    def test_dot_github_forbidden_workflow_path_is_matched(self):
        self.assertEqual(
            classify_risk(POLICY, [".github/workflows/deploy-production.yml"]),
            "forbidden",
        )

    def test_high_risk_is_not_low_risk_when_mixed_with_docs(self):
        self.assertEqual(classify_risk(POLICY, ["docs/readme.md", "contracts/api.json"]), "high")

    def test_mixed_low_and_unclassified_paths_are_medium(self):
        self.assertEqual(classify_risk(POLICY, ["README.md", "src/app.py"]), "medium")

    def test_only_all_low_risk_paths_are_low(self):
        self.assertEqual(classify_risk(POLICY, ["README.md", "docs/guide.md"]), "low")

    def test_tokenomics_and_entitlement_paths_are_high_risk(self):
        self.assertEqual(classify_risk(POLICY, ["docs/economy/tokenomics.md"]), "high")
        self.assertEqual(classify_risk(POLICY, ["src/core/vpn/entitlement.py"]), "high")

    def test_double_star_patterns_match_root_and_nested_paths(self):
        self.assertEqual(classify_risk(POLICY, ["credentials.pem"]), "forbidden")
        self.assertEqual(classify_risk(POLICY, ["nested/credentials.pem"]), "forbidden")

    def test_file_and_patch_budgets_fail_closed(self):
        self.assertFalse(validate_changed_files(POLICY, ["a.md", "b.md", "c.md", "d.md"])[0])
        self.assertFalse(validate_changed_files(POLICY, ["a.md"], patch_lines=11)[0])


if __name__ == "__main__":
    unittest.main()
