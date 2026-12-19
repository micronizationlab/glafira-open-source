import json
import tomllib
import unittest
from pathlib import Path


class TauriCommunityCatalogueResearchOnlyTests(unittest.TestCase):
    def test_workflow_has_no_source_acquisition_or_secret_path(self):
        workflow = Path(".github/workflows/tauri-community-plugin-source-catalog.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request:", workflow)
        self.assertIn("branches: [main]", workflow)
        self.assertIn("if: github.event_name == 'pull_request'", workflow)
        for forbidden in (
            "pull_request_target",
            "  push:",
            "workflow_dispatch:",
            "  acquire:",
            "GLAFIRA_APPROVED_HTTPS_PROXY",
            "upload-artifact",
            "fetch_tauri_community_plugin_sources.py \\",
        ):
            self.assertNotIn(forbidden, workflow)

    def test_catalogue_remains_a_research_inventory_only(self):
        catalog = json.loads(
            Path("experiments/tauri-community-plugin-catalog/catalog.json").read_text(encoding="utf-8")
        )
        self.assertEqual(catalog["entry_count"], 55)
        self.assertEqual(catalog["unique_repository_count"], 49)
        self.assertEqual(len(catalog["entries"]), 55)

    def test_current_desktop_has_no_community_plugin_dependency(self):
        production = tomllib.loads(
            Path("apps/mother-desktop/src-tauri/Cargo.toml").read_text(encoding="utf-8")
        )
        plugin_names = {
            name for name in production["dependencies"]
            if name.startswith("tauri-plugin-")
        }
        self.assertEqual(
            plugin_names,
            {"tauri-plugin-updater", "tauri-plugin-store", "tauri-plugin-window-state", "tauri-plugin-notification", "tauri-plugin-dialog", "tauri-plugin-opener", "tauri-plugin-single-instance", "tauri-plugin-os", "tauri-plugin-positioner", "tauri-plugin-global-shortcut", "tauri-plugin-clipboard-manager", "tauri-plugin-autostart"},
        )
        source = Path("apps/mother-desktop/src-tauri/src/main.rs").read_text(encoding="utf-8")
        self.assertIn("tauri_plugin_updater::Builder", source)
        self.assertIn("tauri_plugin_store::Builder", source)
        self.assertIn("tauri_plugin_window_state::Builder", source)
        self.assertIn("tauri_plugin_notification::init()", source)
        self.assertIn("tauri_plugin_dialog::init()", source)
        self.assertIn("tauri_plugin_opener::init()", source)
        self.assertIn("tauri_plugin_single_instance::init(|_app, _argv, _cwd| {})", source)
        self.assertIn("tauri_plugin_os::init()", source)
        self.assertIn("tauri_plugin_clipboard_manager::init()", source)
        self.assertIn("tauri_plugin_autostart::init(tauri_plugin_autostart::MacosLauncher::LaunchAgent, None)", source)


if __name__ == "__main__":
    unittest.main()
