import unittest

from scripts.classify_ci_scope import FLAGS, classify_paths


class ClassifyCIScopeTests(unittest.TestCase):
    def assert_scope(self, paths, enabled):
        actual = classify_paths(paths)
        self.assertEqual(set(actual), set(FLAGS))
        self.assertEqual(
            {name for name, value in actual.items() if value},
            set(enabled),
        )

    def test_governance_documentation_runs_no_application_matrix(self):
        self.assert_scope(["AGENTS.md", "docs/governance/CI_SCOPE_POLICY.md"], set())

    def test_architecture_documentation_runs_only_architecture_validator(self):
        self.assert_scope(
            ["docs/architecture/adr/0001-example.md"],
            {"run_architecture"},
        )

    def test_design_tokens_run_only_design_checks(self):
        self.assert_scope(["docs/design/tokens.json"], {"run_design"})

    def test_design_assets_run_design_and_provenance_checks(self):
        self.assert_scope(
            ["docs/design/asset-ledger.csv"],
            {"run_design", "run_license"},
        )

    def test_github_issue_templates_are_documentation_only(self):
        self.assert_scope([".github/ISSUE_TEMPLATE/bug.yml"], set())

    def test_active_agent_task_contracts_are_governance_only(self):
        self.assert_scope(
            [".autonomy/README.md", ".autonomy/tasks/active/android-outbox-budget-policy-001.json"],
            set(),
        )

    def test_completed_agent_task_contracts_are_governance_only(self):
        self.assert_scope(
            [
                ".autonomy/tasks/completed/android-outbox-budget-policy-001.json",
                ".autonomy/tasks/completed/bridge-tls-private-key-at-rest-001.json",
            ],
            set(),
        )

    def test_pending_backend_task_contracts_are_governance_only(self):
        self.assert_scope(
            [
                ".autonomy/tasks/pending-backend/core-lite-encrypted-backup-restore-275.json",
                ".autonomy/tasks/pending-backend/stage2-design-system-foundation-001.json",
            ],
            set(),
        )

    def test_app_local_markdown_is_documentation_only(self):
        self.assert_scope(
            [
                "apps/android/README.md",
                "apps/mother-core/README.md",
                "apps/mother-desktop/README.md",
            ],
            set(),
        )

    def test_isolated_plugin_host_runs_its_own_tests_and_provenance_checks(self):
        self.assert_scope(
            ["apps/plugin-host/src/glafira_plugin_host/server.py", "apps/plugin-host/tests/test_server.py"],
            {"run_architecture", "run_license", "run_plugin_host_tests"},
        )

    def test_isolated_rust_wasm_plugin_host_runs_its_own_tests_and_provenance_checks(self):
        self.assert_scope(
            ["apps/plugin-host-rs/src/runtime.rs", "apps/plugin-host-rs/tests/runtime_tests.rs"],
            {"run_architecture", "run_license", "run_plugin_host_tests"},
        )

    def test_android_source_move_into_governance_keeps_android_checks(self):
        self.assert_scope(
            [
                "apps/android/app/src/main/java/com/glafira/mobile/MainActivity.kt",
                ".autonomy/tasks/active/moved-source.json",
            ],
            {"run_android", "run_architecture", "run_license"},
        )

    def test_android_source_with_completed_archive_keeps_android_checks(self):
        self.assert_scope(
            [
                "apps/android/app/src/main/java/com/glafira/mobile/MainActivity.kt",
                ".autonomy/tasks/completed/moved-source.json",
            ],
            {"run_android", "run_architecture", "run_license"},
        )

    def test_android_source_with_pending_backend_task_keeps_android_checks(self):
        self.assert_scope(
            [
                "apps/android/app/src/main/java/com/glafira/mobile/MainActivity.kt",
                ".autonomy/tasks/pending-backend/moved-source.json",
            ],
            {"run_android", "run_architecture", "run_license"},
        )

    def test_root_license_file_is_documentation_only(self):
        self.assert_scope(["LICENSE"], set())

    def test_android_changes_run_android_only(self):
        self.assert_scope(
            ["apps/android/app/src/main/AndroidManifest.xml"],
            {"run_android", "run_architecture", "run_license"},
        )

    def test_core_lite_changes_run_core_lite_only(self):
        self.assert_scope(
            ["apps/mother-core/src/glafira/main.py"],
            {"run_core_lite", "run_architecture", "run_license"},
        )

    def test_desktop_changes_run_desktop_only(self):
        self.assert_scope(
            ["apps/mother-desktop/src/main.ts"],
            {"run_desktop", "run_architecture", "run_license"},
        )

    def test_contract_changes_run_all_clients_and_compatibility_checks(self):
        self.assert_scope(
            ["contracts/v1/openapi.yaml"],
            {
                "run_android", "run_core_lite", "run_desktop",
                "run_architecture", "run_python_tests",
            },
        )

    def test_workflow_changes_run_full_matrix(self):
        self.assertEqual(classify_paths([".github/workflows/pr-gate.yml"]), {
            name: True for name in FLAGS
        })

    def test_unknown_paths_fail_closed(self):
        self.assertEqual(classify_paths(["unclassified-binary.dat"]), {
            name: True for name in FLAGS
        })

    def test_ci_scope_unit_tests_do_not_trigger_app_builds(self):
        self.assert_scope(
            ["scripts/tests/test_classify_ci_scope.py"],
            {"run_python_tests"},
        )

    def test_offline_spki_pin_deriver_runs_python_tests_only(self):
        self.assert_scope(
            ["scripts/derive_spki_pin.py"],
            {"run_python_tests"},
        )

    def test_dependency_fingerprint_checker_targets_android_and_desktop(self):
        self.assert_scope(
            ["scripts/verify_dependency_fingerprints.py"],
            {"run_android", "run_desktop"},
        )

    def test_shared_test_runner_targets_core_lite_and_python_tests(self):
        self.assert_scope(
            ["scripts/run_unit_tests.py"],
            {"run_core_lite", "run_python_tests"},
        )

    def test_empty_diff_fails_closed(self):
        self.assertEqual(classify_paths([]), {name: True for name in FLAGS})


if __name__ == "__main__":
    unittest.main()
