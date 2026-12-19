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
            "tauri-plugin-single-instance": "=2.5.5",
            "tauri-plugin-os": "=2.4.0",
            "tauri-plugin-positioner": "=2.4.0",
            "tauri-plugin-global-shortcut": "=2.4.1",
            "tauri-plugin-autostart": "=2.7.0",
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

    def test_all_four_selected_plugins_are_registered_in_desktop_builder(self):
        source = Path("apps/mother-desktop/src-tauri/src/main.rs").read_text(encoding="utf-8")
        self.assertIn("tauri_plugin_store::Builder::default().build()", source)
        self.assertIn("tauri_plugin_window_state::Builder::default()", source)
        self.assertIn("tauri_plugin_updater::Builder::new().build()", source)
        self.assertIn("tauri_plugin_notification::init()", source)
        self.assertIn("tauri_plugin_dialog::init()", source)
        self.assertIn("tauri_plugin_opener::init()", source)
        self.assertIn("tauri_plugin_single_instance::init(|_app, _argv, _cwd| {})", source)
        self.assertIn("tauri_plugin_os::init()", source)
        self.assertIn("tauri_plugin_positioner::init()", source)
        self.assertIn("tauri_plugin_global_shortcut::Builder::new().build()", source)
        self.assertIn("tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, None)", source)

    def test_workflow_acquires_only_on_trusted_main_and_keeps_pr_secret_free(self):
        workflow = Path(".github/workflows/tauri-plugin-source-cache.yml").read_text(encoding="utf-8")
        tests_job = workflow.split("  tests:", 1)[1].split("  acquire:", 1)[0]
        acquire_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("if: github.event_name == 'pull_request' || github.event_name == 'workflow_dispatch'", tests_job)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", tests_job)
        self.assertNotIn("pull_request_target", workflow)
        push_trigger = workflow.split("  push:", 1)[1].split("  workflow_dispatch:", 1)[0]
        self.assertIn("branches: ['**']", push_trigger)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("github.event_name == 'push'", workflow.split("  validate-committed-locks:", 1)[1].split("  acquire:", 1)[0])
        self.assertIn(
            "if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request'",
            acquire_job,
        )
        self.assertRegex(acquire_job, r'ref:\s*"?\$\{\{\s*github\.sha\s*\}\}"?')
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", acquire_job)
        self.assertNotIn("GLAFIRA_REQUIRE_APPROVED_PROXY", acquire_job)
        self.assertNotIn("GITHUB_TOKEN", acquire_job)
        self.assertIn("direct HTTPS to official registries", acquire_job)
        direct_job = workflow.split("  validate-committed-locks:", 1)[1].split("  acquire:", 1)[0]
        self.assertIn("cargo fetch --locked", direct_job)
        self.assertIn("cargo vendor --locked", direct_job)
        self.assertIn("npm ci --ignore-scripts --no-audit --no-fund", direct_job)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", direct_job)
        self.assertNotIn("GITHUB_TOKEN", direct_job)
        self.assertIn("cargo fetch --locked", acquire_job)
        self.assertIn("cargo vendor --locked", acquire_job)
        self.assertIn("npm ci --ignore-scripts --no-audit --no-fund", acquire_job)
        validation_job = workflow.split("  validate-committed-locks:", 1)[1].split("  acquire:", 1)[0]
        self.assertIn("cargo generate-lockfile", validation_job)
        self.assertIn("git push origin", validation_job)
        self.assertIn("if: github.event_name == 'push' && github.ref != 'refs/heads/main'", validation_job)
        self.assertIn("upload-artifact", validation_job)
        self.assertNotIn("npm install --package-lock-only", workflow)
        self.assertIn("dtolnay/rust-toolchain@1.94.0", workflow)
        self.assertIn("actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020", acquire_job)
        self.assertIn('name: GLAFIRA-Tauri-Verified-Source-Evidence', acquire_job)


    def test_committed_locks_pin_registry_crates_and_npm_integrity(self):
        cargo_lock = tomllib.loads(
            Path("experiments/tauri-plugin-catalog/Cargo.lock").read_text(encoding="utf-8")
        )
        registry_packages = [
            package for package in cargo_lock["package"]
            if package.get("source", "").startswith("registry+")
        ]
        self.assertTrue(registry_packages)
        self.assertTrue(all(package.get("checksum") for package in registry_packages))
        names = {package["name"] for package in cargo_lock["package"]}
        self.assertIn("tauri-plugin-positioner", names)
        self.assertIn("tauri-plugin-global-shortcut", names)
        self.assertIn("tauri-plugin-clipboard-manager", names)
        self.assertIn("tauri-plugin-autostart", names)
        npm_lock = json.loads(
            Path("experiments/tauri-plugin-catalog/package-lock.json").read_text(encoding="utf-8")
        )
        npm_packages = [
            package for name, package in npm_lock["packages"].items()
            if name and package.get("resolved")
        ]
        self.assertTrue(npm_packages)
        self.assertTrue(all(package.get("integrity") for package in npm_packages))


    def test_rustsec_unmaintained_notices_are_narrowly_expiring(self):
        config = Path("experiments/tauri-plugin-catalog/osv-scanner.toml").read_text(encoding="utf-8")
        for advisory in ("RUSTSEC-2026-0370", "RUSTSEC-2026-0371", "RUSTSEC-2026-0372"):
            self.assertIn(advisory, config)
        self.assertIn("effectiveUntil = 2027-03-19", config)
        self.assertIn("no patched versions", config.lower())


    def test_sbom_scanner_exceptions_are_equally_narrow_and_expiring(self):
        config = Path("docs/sbom/osv-scanner.toml").read_text(encoding="utf-8")
        for advisory in ("RUSTSEC-2026-0370", "RUSTSEC-2026-0371", "RUSTSEC-2026-0372"):
            self.assertIn(advisory, config)
        self.assertIn("effectiveUntil = 2027-03-19", config)
        self.assertIn("no patched versions", config.lower())

    def test_catalog_documentation_defers_unused_official_plugins(self):
        readme = Path("experiments/tauri-plugin-catalog/README.md").read_text(encoding="utf-8")
        self.assertIn("only official Tauri plugin packages already used", readme)
        self.assertIn("30-plugin", readme)
        self.assertIn("research-only", readme)
        self.assertIn("Production integration", readme)
        self.assertIn("evidence artifact is not a build input", readme.lower())


if __name__ == "__main__":
    unittest.main()
