import io
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
import zipfile
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from acquire_android_peripheral_sources import (
    SameOriginRedirectHandler,
    license_paths,
    extract_metadata,
    metadata_member_priority,
    read_limited,
    request_bytes,
    safe_metadata_path,
    validate_proxy_url,
    validate_repository,
)


class AndroidPeripheralSourceAcquisitionTests(unittest.TestCase):
    def test_nested_metadata_is_extracted_with_candidate_counts(self):
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("repo-abc/LICENSE", "Apache-2.0")
            archive.writestr("repo-abc/Cargo.lock", "[[package]]")
            archive.writestr("repo-abc/vendor/component/LICENSE", "MIT")
            archive.writestr("repo-abc/plugins/native/build.gradle.kts", "plugins {}")
        with tempfile.TemporaryDirectory() as temporary:
            found, stats = extract_metadata(payload.getvalue(), Path(temporary))
            self.assertEqual(stats["license_candidate_count"], 2)
            self.assertEqual(stats["manifest_candidate_count"], 2)
            self.assertFalse(stats["metadata_truncated"])
            self.assertTrue((Path(temporary) / "LICENSE").is_file())
            self.assertTrue((Path(temporary) / "vendor/component/LICENSE").is_file())

    def test_post_merge_acquisition_uses_only_trusted_main(self):
        workflow = Path(".github/workflows/android-peripheral-source-cache.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request_target:" + chr(10) + "    types: [closed]", workflow)
        self.assertIn("github.event.pull_request.merged == true", workflow)
        self.assertIn("github.event.pull_request.base.ref == 'main'", workflow)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", workflow)
        self.assertIn("ref: ${{ github.event.pull_request.merge_commit_sha || github.sha }}", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertIn("path: |" + chr(10) + "            out/android-peripheral-source-cache/inventory.json", workflow)
        self.assertNotIn("out/android-peripheral-source-cache/metadata/", workflow)
        self.assertIn("if: github.event_name != 'pull_request_target'", workflow)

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

    def test_proxy_validation_requires_explicit_port_and_rejects_credentials(self):
        self.assertEqual(validate_proxy_url("http://proxy.internal:3128"), "http://proxy.internal:3128")
        for invalid in ("https://proxy.internal:3128", "http://user:pass@proxy.internal:3128", "http://proxy.internal", "http://proxy.internal:3128/path"):
            with self.subTest(proxy=invalid), self.assertRaises(ValueError):
                validate_proxy_url(invalid)

    def test_request_requires_proxy_and_clears_no_proxy_bypass(self):
        class Response(io.BytesIO):
            headers = {}

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback):
                self.close()

        class Opener:
            def open(self, request, timeout):
                self.assert_empty_bypass()
                return Response(b"ok")

            @staticmethod
            def assert_empty_bypass():
                if os.environ.get("NO_PROXY") or os.environ.get("no_proxy"):
                    raise AssertionError("proxy bypass environment was not cleared")

        with patch.dict(
            os.environ,
            {
                "GLAFIRA_APPROVED_HTTPS_PROXY": "http://proxy.internal:3128",
                "NO_PROXY": "api.github.com",
                "no_proxy": "api.github.com",
            },
            clear=True,
        ), patch("acquire_android_peripheral_sources.urllib.request.build_opener", return_value=Opener()):
            self.assertEqual(request_bytes("https://api.github.com/repos/owner/repo", 10), b"ok")

        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "GLAFIRA_APPROVED_HTTPS_PROXY is required"):
                request_bytes("https://api.github.com/repos/owner/repo", 10)

    def test_metadata_extraction_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / "metadata"
            destination.mkdir()
            outside = root / "outside"
            outside.mkdir()
            (destination / "escape").symlink_to(outside, target_is_directory=True)
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("repo/escape/LICENSE", b"not written")
            with self.assertRaisesRegex(ValueError, "escapes destination"):
                extract_metadata(archive.getvalue(), destination)
            self.assertFalse((outside / "LICENSE").exists())

    def test_metadata_path_rejects_windows_drive_components(self):
        for unsafe in ("repo/D:/LICENSE", "repo/C:\\LICENSE", "repo/..\\LICENSE", "repo/sub\\LICENSE"):
            with self.subTest(path=unsafe):
                self.assertIsNone(safe_metadata_path(unsafe))

    def test_rejects_non_github_and_non_https_urls_before_network(self):
        with self.assertRaises(ValueError):
            request_bytes("http://api.github.com/repos/example/project", 1024)
        with self.assertRaises(ValueError):
            request_bytes("https://attacker.example/collect", 1024)


if __name__ == "__main__":
    unittest.main()
