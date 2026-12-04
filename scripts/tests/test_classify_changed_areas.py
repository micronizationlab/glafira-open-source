import subprocess
import sys
import unittest

from scripts.classify_changed_areas import classify_path, classify_paths


class ChangedAreaClassifierTests(unittest.TestCase):
    def test_docs_only_does_not_trigger_platform_or_policy_jobs(self):
        result = classify_paths(["README.md", "docs/products/PRODUCT_FAMILY_AND_ROLES.md"])
        self.assertEqual(result, dict(architecture=False, licenses=False,
                                      accessibility=False, policy=False, android=False))

    def test_architecture_paths_select_architecture(self):
        self.assertEqual(classify_path("MASTER_ARCHITECTURE.md"), {"architecture"})

    def test_android_source_selects_android(self):
        self.assertEqual(classify_path("apps/android/app/src/main/MainActivity.kt"), {"android"})

    def test_policy_scripts_select_policy(self):
        self.assertEqual(classify_path("scripts/bots/pr_audit.py"), {"policy"})

    def test_pr_gate_workflow_change_selects_all_affected_gates(self):
        self.assertEqual(classify_path(".github/workflows/pr-gate.yml"),
                         {"architecture", "licenses", "accessibility", "policy", "android"})

    def test_lock_and_dependency_manifests_select_license_audit(self):
        self.assertIn("licenses", classify_path("apps/android/gradle/libs.versions.toml"))
        self.assertIn("licenses", classify_path("package-lock.json"))

    def test_design_tokens_select_accessibility(self):
        self.assertEqual(classify_path("docs/design/tokens.json"), {"accessibility"})

    def test_nested_workflow_files_are_classified(self):
        self.assertIn("policy", classify_path(".github/workflows/trusted-pr-policy-audit.yml"))

    def test_path_separator_is_normalized(self):
        self.assertIn("android", classify_path(r"apps\android\app\build.gradle"))

    def test_stdin_nul_cli_preserves_multiple_paths(self):
        result = subprocess.run(
            [sys.executable, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "classify_changed_areas.py"), "--stdin-nul"],
            input=b"apps/android/app/build.gradle\0docs/architecture/README.md\0",
            capture_output=True, text=True, check=True,
        )
        self.assertIn('"android": true', result.stdout)
        self.assertIn('"architecture": true', result.stdout)
        self.assertIn('"architecture": false', result.stdout)

    def test_paths_json_rejects_objects_and_strings(self):
        script = __import__("pathlib").Path(__file__).resolve().parents[1] / "classify_changed_areas.py"
        for value in ('{"path":"apps/android"}', '"apps/android"'):
            result = subprocess.run(
                [sys.executable, str(script), "--paths-json", value],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("paths must be an array of strings", result.stderr)
    def test_unknown_docs_are_not_overclassified(self):
        self.assertEqual(classify_path("docs/products/FAQ.md"), set())


if __name__ == "__main__":
    unittest.main()
