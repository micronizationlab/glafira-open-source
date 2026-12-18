import gzip
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from unittest.mock import patch

from scripts.fetch_rust_wasm_source_catalog import (
    build_source_opener,
    license_status,
    metadata_kind,
    parse_github_repository,
    safe_metadata_path,
    verify_gzip_integrity,
    validate_proxy_url,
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

    def test_archive_metadata_paths_reject_posix_and_windows_traversal(self):
        self.assertEqual(safe_metadata_path("repo/LICENSE"), PurePosixPath("LICENSE"))
        for unsafe in (
            "repo/../../etc/passwd",
            "/absolute/LICENSE",
            r"repo/..\\..\\escape\\LICENSE",
            r"C:\\repo\\LICENSE",
        ):
            with self.subTest(path=unsafe):
                self.assertIsNone(safe_metadata_path(unsafe))

    def test_license_and_manifest_detection(self):
        self.assertEqual(metadata_kind(PurePosixPath("LICENSE-MIT")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("NOTICE.txt")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("Cargo.toml")), "manifest")
        self.assertEqual(metadata_kind(PurePosixPath("README.md")), "readme")
        self.assertIsNone(metadata_kind(PurePosixPath("src/lib.rs")))

    def test_license_status_does_not_treat_noassertion_as_identified(self):
        self.assertEqual(license_status("NOASSERTION", ["NOTICE.txt"]), "license_file_present_unreviewed")
        self.assertEqual(license_status(None, []), "UNKNOWN")
        self.assertEqual(license_status("MIT", ["LICENSE"]), "spdx_reported_unreviewed")

    def test_gzip_integrity_reads_and_validates_complete_stream(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "source.tar.gz"
            with gzip.open(path, "wb") as stream:
                stream.write(b"bounded source archive fixture")
            verify_gzip_integrity(path)
            path.write_bytes(path.read_bytes()[:-5])
            with self.assertRaises((EOFError, OSError)):
                verify_gzip_integrity(path)

    def test_proxy_validation_rejects_tls_proxy_and_embedded_credentials(self):
        self.assertEqual(validate_proxy_url("http://proxy.internal:3128"), "http://proxy.internal:3128")
        for invalid in ("https://proxy.internal:3128", "http://user:pass@proxy.internal:3128"):
            with self.subTest(proxy=invalid), self.assertRaises(ValueError):
                validate_proxy_url(invalid)

    def test_proxy_policy_fails_closed_when_secret_is_missing(self):
        with patch.dict("os.environ", {"GLAFIRA_REQUIRE_APPROVED_PROXY": "1"}, clear=True):
            with self.assertRaises(RuntimeError):
                build_source_opener()


if __name__ == "__main__":
    unittest.main()
