import tempfile
import unittest
from pathlib import Path

from scripts.bots.common.policy import classify_risk, load_policy, matches_pattern, validate_changed_files

POLICY = {
    "budgets": {"max_files_changed": 3, "max_patch_lines": 10},
    "paths": {
        "forbidden": ["infra/secrets/**", ".github/workflows/deploy-production.yml", "**/*.pem", "**/secrets/**"],
        "high_risk": [
            "contracts/**", "src/security/**", "docs/economy/**",
            "**/*token*", "**/*ledger*", "**/*entitlement*",
            "app/**/payment/**", "desktop-bridge/**/credential/**",
            "windows-agent/**/credential/**",
        ],
        "low_risk_auto_merge": ["docs/**", "*.md"],
    },
}


class PolicyTests(unittest.TestCase):
    def test_forbidden_overrides_all_other_rules(self):
        self.assertEqual(classify_risk(POLICY, ["docs/readme.md", "infra/secrets/a.yml"]), "forbidden")

    def test_dot_github_forbidden_workflow_path_is_matched(self):
        self.assertEqual(classify_risk(POLICY, [".github/workflows/deploy-production.yml"]), "forbidden")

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

    def test_nested_wildcards_match_payment_and_credential_paths(self):
        self.assertEqual(classify_risk(POLICY, ["app/mobile/payment/provider.py"]), "high")
        self.assertEqual(classify_risk(POLICY, ["desktop-bridge/linux/credential/store.py"]), "high")
        self.assertEqual(classify_risk(POLICY, ["windows-agent/service/credential/token.py"]), "high")

    def test_path_matching_is_case_insensitive_and_preserves_dot_paths(self):
        self.assertEqual(classify_risk(POLICY, [".GITHUB/WORKFLOWS/DEPLOY-PRODUCTION.YML"]), "forbidden")
        self.assertEqual(classify_risk(POLICY, ["INFRA/SECRETS/Prod.env"]), "forbidden")

    def test_file_and_patch_budgets_fail_closed(self):
        self.assertFalse(validate_changed_files(POLICY, ["a.md", "b.md", "c.md", "d.md"])[0])
        self.assertFalse(validate_changed_files(POLICY, ["a.md"], patch_lines=11)[0])

    def test_missing_or_invalid_policy_fails_closed(self):
        with self.assertRaises(FileNotFoundError):
            load_policy("missing-policy-file.yaml")
        with tempfile.TemporaryDirectory() as directory:
            policy_path = Path(directory) / "policy.yaml"
            policy_path.write_text("version: 1\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_policy(str(policy_path))

    def test_policy_schema_rejects_wrong_section_types_and_owner_exceptions(self):
        with tempfile.TemporaryDirectory() as directory:
            policy_path = Path(directory) / "policy.json"
            policy_path.write_text(
                '{"version": 1, "paths": [], "review": {}, "budgets": {}}',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_policy(str(policy_path))
            policy_path.write_text(
                '{"version": 1, "paths": {"forbidden": [], "high_risk": [], "low_risk_auto_merge": []}, "review": {"owner_approved_prs": [26]}, "budgets": {}}',
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_policy(str(policy_path))

    def test_pattern_with_nested_double_star_matches_subdirectories(self):
        self.assertTrue(matches_pattern("app/mobile/payment/x.py", "app/**/payment/**"))

    def test_repository_policy_json_loads_and_has_no_per_sha_owner_gate(self):
        repository_root = Path(__file__).resolve().parents[3]
        policy = load_policy(str(repository_root / ".github" / "ai-policy.json"))
        self.assertEqual(classify_risk(policy, ["infra/secrets/prod.env"]), "forbidden")
        self.assertEqual(classify_risk(policy, ["app/mobile/payment/provider.py"]), "high")
        self.assertFalse(policy["review"]["require_human_for_high_risk"])
        self.assertEqual(policy["review"].get("owner_required_paths", []), [])
        self.assertTrue(policy["pr"]["auto_merge_enabled"])


if __name__ == "__main__":
    unittest.main()
