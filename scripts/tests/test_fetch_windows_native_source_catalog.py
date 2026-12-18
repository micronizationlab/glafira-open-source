import gzip
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath
from unittest.mock import patch

from scripts.fetch_windows_native_source_catalog import (
    SameOriginRedirectHandler,
    build_opener,
    metadata_kind,
    metadata_member_priority,
    safe_metadata_path,
    verify_gzip_integrity,
    validate_proxy_url,
)


class WindowsNativeSourceCatalogTests(unittest.TestCase):
    def test_license_and_manifest_detection(self):
        self.assertEqual(metadata_kind(PurePosixPath("LICENSE-MIT")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("NOTICE.txt")), "license")
        self.assertEqual(metadata_kind(PurePosixPath("Cargo.toml")), "manifest")
        self.assertEqual(metadata_kind(PurePosixPath("README.md")), "readme")

    def test_root_and_first_level_manifests_precede_deep_vendored_licenses(self):
        import tarfile
        root_manifest = tarfile.TarInfo("repository/Cargo.lock")
        first_level_manifest = tarfile.TarInfo("repository/packages/native/CMakeLists.txt")
        deep_license = tarfile.TarInfo("repository/vendor/deep/component/LICENSE")
        self.assertLess(metadata_member_priority(root_manifest), metadata_member_priority(deep_license))
        self.assertLess(metadata_member_priority(first_level_manifest), metadata_member_priority(deep_license))

    def test_windows_project_manifests_are_detected(self):
        self.assertEqual(metadata_kind(PurePosixPath("src/Native.csproj")), "manifest")
        self.assertEqual(metadata_kind(PurePosixPath("src/packages.lock.json")), "manifest")

    def test_paths_reject_posix_and_windows_traversal(self):
        self.assertEqual(safe_metadata_path("repo/LICENSE"), PurePosixPath("LICENSE"))
        for unsafe in (
            "repo/../../etc/passwd", "/absolute/LICENSE",
            r"repo/..\escape\LICENSE", r"C:\repo\LICENSE",
            "repo/CON.txt", "repo/file:stream", "repo/trailing./LICENSE",
        ):
            with self.subTest(path=unsafe):
                self.assertIsNone(safe_metadata_path(unsafe))

    def test_cross_origin_redirect_is_rejected(self):
        handler = SameOriginRedirectHandler()
        request = urllib.request.Request("https://api.github.com/repos/example/project")
        with self.assertRaises(urllib.error.HTTPError):
            handler.redirect_request(request, None, 302, "Found", {}, "https://attacker.example/collect")

    def test_same_origin_redirect_is_allowed(self):
        handler = SameOriginRedirectHandler()
        request = urllib.request.Request("https://api.github.com/repos/example/project")
        result = handler.redirect_request(request, None, 302, "Found", {}, "https://api.github.com/repos/new/project")
        self.assertEqual(result.full_url, "https://api.github.com/repos/new/project")

    def test_proxy_validation_rejects_tls_scheme_and_credentials(self):
        self.assertEqual(validate_proxy_url("http://proxy.internal:3128"), "http://proxy.internal:3128")
        for invalid in ("https://proxy.internal:3128", "http://user:pass@proxy.internal:3128"):
            with self.subTest(proxy=invalid), self.assertRaises(ValueError):
                validate_proxy_url(invalid)

    def test_proxy_requirement_fails_closed(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(RuntimeError):
                build_opener()

    def test_proxy_is_mandatory_without_opt_in_flag(self):
        with patch.dict("os.environ", {"GLAFIRA_REQUIRE_APPROVED_PROXY": "0"}, clear=True):
            with self.assertRaises(RuntimeError):
                build_opener()

    def test_gzip_integrity_rejects_truncated_stream(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "archive.tar.gz"
            with gzip.open(path, "wb") as stream:
                stream.write(b"GLAFIRA test archive")
            verify_gzip_integrity(path)
            path.write_bytes(path.read_bytes()[:-5])
            with self.assertRaises((EOFError, OSError)):
                verify_gzip_integrity(path)


if __name__ == "__main__":
    unittest.main()
