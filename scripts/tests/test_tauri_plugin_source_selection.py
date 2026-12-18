import json
import tomllib
import unittest
from pathlib import Path


class TauriPluginSourceSelectionTests(unittest.TestCase):
    def test_rust_catalog_matches_exact_production_plugin_dependencies(self):
        production = tomllib.loads(
            Path("apps/mother-desktop/src-tauri/Cargo.toml").read_text(encoding="utf-8")
        )
        catalog = tomllib.loads(
            Path("experiments/tauri-plugin-catalog/Cargo.toml").read_text(encoding="utf-8")
        )
        expected_core = {
            "tauri-plugin-store": "=2.5.1",
            "tauri-plugin-updater": "=2.14.1",
            "tauri-plugin-window-state": "=2.5.1",
            "tauri-plugin-notification": "=2.8.1",
            "tauri-plugin-dialog": "=2.9.0",
            "tauri-plugin-opener": "=2.7.3",
        }
        def pinned_version(value):
            return value["version"] if isinstance(value, dict) else value

        actual = {
            name: pinned_version(value)
            for name, value in production["dependencies"].items()
            if name.startswith("tauri-plugin-")
        }
        selected = {
            name: pinned_version(value)
            for name, value in catalog["dependencies"].items()
        }
        for name, version in expected_core.items():
            self.assertEqual(actual.get(name), version)
        self.assertEqual(selected, actual)

    def test_npm_catalog_contains_only_the_current_updater_wrapper(self):
        production = json.loads(
            Path("apps/mother-desktop/package.json").read_text(encoding="utf-8")
        )
        catalog = json.loads(
            Path("experiments/tauri-plugin-catalog/package.json").read_text(encoding="utf-8")
        )
        expected = {"@tauri-apps/plugin-updater": "2.14.1"}
        actual = {
            name: version
            for name, version in production["dependencies"].items()
            if name.startswith("@tauri-apps/plugin-")
        }
        self.assertEqual(actual, expected)
        self.assertEqual(catalog["dependencies"], expected)

    def test_all_five_selected_plugins_are_registered_in_desktop_builder(self):
        source = Path("apps/mother-desktop/src-tauri/src/main.rs").read_text(encoding="utf-8")
        self.assertIn("tauri_plugin_store::Builder::default().build()", source)
        self.assertIn("tauri_plugin_window_state::Builder::default()", source)
        self.assertIn("tauri_plugin_updater::Builder::new().build()", source)
        self.assertIn("tauri_plugin_notification::init()", source)
        self.assertIn("tauri_plugin_dialog::init()", source)
        self.assertIn("tauri_plugin_opener::init()", source)
        self.assertIn("tauri_plugin_single_instance::init(|_app, _argv, _cwd| {})", source)

    def test_workflow_acquires_only_on_trusted_main_and_keeps_pr_secret_free(self):
        workflow = Path(".github/workflows/tauri-plugin-source-cache.yml").read_text(encoding="utf-8")
        tests_job = workflow.split("  tests:", 1)[1].split("  acquire:", 1)[0]
        acquire_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("if: github.event_name == 'pull_request'", tests_job)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", tests_job)
        self.assertNotIn("pull_request_target", workflow)
        push_trigger = workflow.split("  push:", 1)[1].split("  workflow_dispatch:", 1)[0]
        self.assertIn("branches: [main]", push_trigger)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn(
            "if: ${{ github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main') }}",
            acquire_job,
        )
        self.assertIn("ref: ${{ github.sha }}", acquire_job)
        self.assertIn("GLAFIRA_APPROVED_HTTPS_PROXY", acquire_job)
        self.assertLess(acquire_job.index("Require the owner-approved HTTPS proxy"), acquire_job.index("actions/checkout"))
        self.assertIn("actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020", acquire_job)
        self.assertIn('name: GLAFIRA-Tauri-Current-Plugin-Source-Cache', acquire_job)

    def test_catalog_documentation_defers_unused_official_plugins(self):
        readme = Path("experiments/tauri-plugin-catalog/README.md").read_text(encoding="utf-8")
        self.assertIn("only official Tauri plugin packages selected for the current GLAFIRA Mother Desktop runtime", readme)
        self.assertIn("30-plugin", readme)
        self.assertIn("research-only", readme)
        self.assertIn("No production manifest", readme)


if __name__ == "__main__":
    unittest.main()
