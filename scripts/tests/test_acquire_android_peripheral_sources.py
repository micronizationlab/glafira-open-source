import io
import sys
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from acquire_android_peripheral_sources import (
    SameOriginRedirectHandler,
    license_paths,
    read_limited,
    request_bytes,
    validate_proxy_url,
    validate_repository,
)


class AndroidPeripheralSourceAcquisitionTests(unittest.TestCase):
    def test_repository_identifier_is_bounded(self):
        self.assertEqual(validate_repository("owner/repo"), "owner/repo")
        for invalid in ("../repo", "owner/../repo", "https://github.com/owner/repo", "owner"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    validate_repository(invalid)

    def test_read_limited_rejects_oversized_stream(self):
        with self.assertRaises(ValueError):
            read_limited(io.BytesIO(b"12345"), 4)

    def test_read_limited_accepts_within_limit(self):
        self.assertEqual(read_limited(io.BytesIO(b"1234"), 4), b"1234")

    def test_license_inventory_is_metadata_only(self):
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("repo-abc/LICENSE", "BSD license")
            archive.writestr("repo-abc/src/Main.kt", "not executed")
            archive.writestr("repo-abc/NOTICE.txt", "notice")
        found = license_paths(payload.getvalue())
        self.assertEqual(found, ["repo-abc/LICENSE", "repo-abc/NOTICE.txt"])

    def test_unsafe_archive_paths_are_rejected_independent_of_host_os(self):
        for unsafe in ("../escape/LICENSE", "..\\escape\\LICENSE", "C:\\escape\\LICENSE"):
            payload = io.BytesIO()
            with zipfile.ZipFile(payload, "w") as archive:
                archive.writestr(unsafe, "bad")
            with self.subTest(path=unsafe), self.assertRaises(ValueError):
                license_paths(payload.getvalue())

    def test_redirect_handler_rejects_cross_origin_redirect(self):
        handler = SameOriginRedirectHandler()
        request = urllib.request.Request("https://api.github.com/repos/example/project")
        with self.assertRaises(urllib.error.HTTPError):
            handler.redirect_request(
                request, None, 302, "Found", {}, "https://attacker.example/collect"
            )

    def test_redirect_handler_allows_same_origin_redirect(self):
        handler = SameOriginRedirectHandler()
        request = urllib.request.Request("https://api.github.com/repos/example/project")
        redirected = handler.redirect_request(
            request, None, 302, "Found", {}, "https://api.github.com/repos/new/project"
        )
        self.assertEqual(redirected.full_url, "https://api.github.com/repos/new/project")

    def test_proxy_validation_rejects_tls_scheme_and_embedded_credentials(self):
        self.assertEqual(validate_proxy_url("http://proxy.internal:3128"), "http://proxy.internal:3128")
        for invalid in ("https://proxy.internal:3128", "http://user:pass@proxy.internal:3128"):
            with self.subTest(proxy=invalid), self.assertRaises(ValueError):
                validate_proxy_url(invalid)

    def test_rejects_non_github_and_non_https_urls_before_network(self):
        with self.assertRaises(ValueError):
            request_bytes("http://api.github.com/repos/example/project", 1024)
        with self.assertRaises(ValueError):
            request_bytes("https://attacker.example/collect", 1024)


if __name__ == "__main__":
    unittest.main()
