import json
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from pathlib import PurePosixPath

from scripts.fetch_tauri_community_plugin_sources import (
    canonical_repository_url,
    metadata_kind,
    metadata_member_priority,
    parse_default_head,
    SameOriginRedirectHandler,
    validate_package_subpath,
    validate_proxy_url,
)


class SourceCatalogTests(unittest.TestCase):
    def test_post_merge_acquisition_uses_only_trusted_main(self):
        workflow = Path(".github/workflows/tauri-community-plugin-source-catalog.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request_target:" + chr(10) + "    types: [closed]", workflow)
        self.assertIn("github.event.pull_request.merged == true", workflow)
        self.assertIn("github.event.pull_request.base.ref == 'main'", workflow)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", workflow)
        self.assertIn("ref: refs/heads/main", workflow)
        self.assertIn("if: github.event_name != 'pull_request_target'", workflow)

    def test_github_monorepo_subpath_is_preserved(self):
        remote, subpath = canonical_repository_url(
            "https://github.com/inKibra/tauri-plugins/tree/main/packages/tauri-plugin-auth"
        )
        self.assertEqual(remote, "https://github.com/inKibra/tauri-plugins.git")
        self.assertEqual(subpath, "packages/tauri-plugin-auth")

    def test_gitlab_and_codeberg_remotes_are_supported(self):
        self.assertEqual(
            canonical_repository_url("https://gitlab.com/cristofa/tauri-plugin-keep-screen-on"),
            ("https://gitlab.com/cristofa/tauri-plugin-keep-screen-on.git", ""),
        )
        self.assertEqual(
            canonical_repository_url("https://codeberg.org/crapsilon/ngx-tauri"),
            ("https://codeberg.org/crapsilon/ngx-tauri.git", ""),
        )

    def test_embedded_credentials_and_http_are_rejected(self):
        with self.assertRaises(ValueError):
            canonical_repository_url("http://github.com/org/repo")
        with self.assertRaises(ValueError):
            canonical_repository_url("https://user:pass@github.com/org/repo")

    def test_default_branch_and_commit_are_pinned(self):
        branch, sha = parse_default_head(
            "ref: refs/heads/main\tHEAD\n"
            "0123456789abcdef0123456789abcdef01234567\tHEAD\n"
        )
        self.assertEqual(branch, "main")
        self.assertEqual(sha, "0123456789abcdef0123456789abcdef01234567")

    def test_missing_symref_fails_closed(self):
        with self.assertRaises(ValueError):
            parse_default_head("0123456789abcdef0123456789abcdef01234567\tHEAD\n")

    def test_catalog_has_exact_official_entry_and_deduplicated_repo_counts(self):
        catalog_path = Path("experiments/tauri-community-plugin-catalog/catalog.json")
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        self.assertEqual(catalog["entry_count"], 55)
        self.assertEqual(len(catalog["entries"]), 55)
        self.assertEqual(catalog["unique_repository_count"], 49)
        self.assertEqual(len({entry["repository_url"] for entry in catalog["entries"]}), 49)

    def test_official_workspace_packages_are_pinned_and_platform_scoped(self):
        catalog = json.loads(Path("experiments/tauri-community-plugin-catalog/catalog.json").read_text(encoding="utf-8"))
        entries = {entry["id"]: entry for entry in catalog["entries"] if entry.get("id")}
        self.assertEqual(entries["official-tauri-store"]["version_marker"], "2.5.1")
        self.assertEqual(entries["official-tauri-window-state"]["platforms"], ["windows", "macos", "linux"])
        self.assertEqual(entries["official-tauri-updater"]["version_marker"], "2.14.1")
        self.assertEqual(entries["official-tauri-plugin-workspace"]["license"], "Apache-2.0 OR MIT")

    def test_package_subpath_is_safe_and_verifiable_path(self):
        self.assertEqual(validate_package_subpath("packages/plugin"), "packages/plugin")
        self.assertIsNone(validate_package_subpath(""))
        for unsafe in ("../escape", r"..\\escape", "/absolute/path", r"C:\\repo\\path"):
            with self.subTest(path=unsafe), self.assertRaises(ValueError):
                validate_package_subpath(unsafe)

    def test_proxy_transport_rejects_tls_scheme_and_credentials(self):
        self.assertEqual(validate_proxy_url("http://proxy.internal:3128"), "http://proxy.internal:3128")
        for invalid in ("https://proxy.internal:3128", "http://user:pass@proxy.internal:3128"):
            with self.subTest(proxy=invalid), self.assertRaises(ValueError):
                validate_proxy_url(invalid)

    def test_api_redirect_rejects_cross_origin(self):
        handler = SameOriginRedirectHandler()
        request = urllib.request.Request("https://api.github.com/repos/example/project")
        with self.assertRaises(urllib.error.HTTPError):
            handler.redirect_request(request, None, 302, "Found", {}, "https://attacker.example/collect")

    def test_root_manifest_is_prioritized_before_nested_license(self):
        root_manifest = __import__("tarfile").TarInfo("repository/Cargo.lock")
        nested_license = __import__("tarfile").TarInfo("repository/vendor/component/LICENSE")
        self.assertLess(metadata_member_priority(root_manifest), metadata_member_priority(nested_license))

    def test_first_level_manifest_is_prioritized_before_deep_license(self):
        first_level_manifest = __import__("tarfile").TarInfo("repository/plugins/store/Cargo.toml")
        deep_license = __import__("tarfile").TarInfo("repository/vendor/deep/component/LICENSE")
        self.assertLess(metadata_member_priority(first_level_manifest), metadata_member_priority(deep_license))

    def test_metadata_classification(self):
        self.assertEqual(metadata_kind(PurePosixPath("LICENSE-MIT")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("NOTICE.txt")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("Cargo.toml")), "manifest")
        self.assertEqual(metadata_kind(PurePosixPath("package.json")), "manifest")
        self.assertEqual(metadata_kind(PurePosixPath("README.md")), "readme")
        self.assertIsNone(metadata_kind(PurePosixPath("src/lib.rs")))


if __name__ == "__main__":
    unittest.main()
