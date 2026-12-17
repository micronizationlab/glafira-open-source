import unittest
from pathlib import PurePosixPath

from scripts.fetch_rust_wasm_source_catalog import (
    metadata_kind,
    parse_github_repository,
    safe_metadata_path,
)


class RustWasmSourceCatalogTests(unittest.TestCase):
    def test_github_repository_url_is_canonical(self):
        self.assertEqual(
            parse_github_repository("https://github.com/bytecodealliance/wasmtime"),
            ("bytecodealliance", "wasmtime"),
        )

    def test_non_github_and_embedded_credentials_are_rejected(self):
        with self.assertRaises(ValueError):
            parse_github_repository("https://gitlab.com/group/project")
        with self.assertRaises(ValueError):
            parse_github_repository("https://user:pass@github.com/org/repo")

    def test_archive_metadata_paths_reject_traversal(self):
        self.assertEqual(safe_metadata_path("repo/LICENSE"), PurePosixPath("LICENSE"))
        self.assertIsNone(safe_metadata_path("repo/../../etc/passwd"))
        self.assertIsNone(safe_metadata_path("/absolute/LICENSE"))

    def test_license_and_manifest_detection(self):
        self.assertEqual(metadata_kind(PurePosixPath("LICENSE-MIT")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("NOTICE.txt")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("Cargo.toml")), "manifest")
        self.assertEqual(metadata_kind(PurePosixPath("README.md")), "readme")
        self.assertIsNone(metadata_kind(PurePosixPath("src/lib.rs")))


if __name__ == "__main__":
    unittest.main()
