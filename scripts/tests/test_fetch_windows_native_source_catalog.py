import gzip
import io
import json
import tarfile
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath
from unittest.mock import patch

from scripts.fetch_windows_native_source_catalog import (
    SameOriginRedirectHandler,
    build_opener,
    extract_metadata,
    metadata_kind,
    metadata_member_priority,
    safe_metadata_path,
    verify_gzip_integrity,
    validate_proxy_url,
    write_source_api_index,
)


class WindowsNativeSourceCatalogTests(unittest.TestCase):
    def test_acquisition_catalog_contains_only_selected_windows_archives(self):
        catalog = json.loads(
            Path("experiments/windows-native-source-catalog/catalog.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            {item["repository"] for item in catalog["sources"]},
            {"microsoft/windows-rs", "microsoft/win32metadata"},
        )
        self.assertEqual(
            {item["repository"] for item in catalog["deferred_sources"]},
            {
                "microsoft/WindowsAppSDK",
                "microsoft/WindowsAppSDK-Samples",
                "microsoft/Windows-classic-samples",
                "microsoft/CsWin32",
            },
        )

    def test_acquisition_runs_only_on_trusted_main_push_or_manual_dispatch(self):
        workflow = Path(".github/workflows/windows-native-source-catalog.yml").read_text(encoding="utf-8")
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("if: github.event_name == 'pull_request'", workflow)
        self.assertIn("${{ github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main') }}", workflow)
        self.assertIn("push:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("ref: refs/heads/main", workflow)
        self.assertEqual(workflow.count("runs-on: ubuntu-latest"), 2)
        tests_job = workflow.split("  tests:", 1)[1].split("  acquire:", 1)[0]
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", tests_job)
        acquire_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("GLAFIRA_APPROVED_HTTPS_PROXY", acquire_job)
        self.assertIn("source-api-index.json", workflow)
        self.assertIn("source-api-index.md", workflow)
        acquire_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("if: ${{ github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main') }}", acquire_job)
        self.assertIn("name: acquire-five-selected-windows-source-archives", acquire_job)
        self.assertIn("ref: refs/heads/main", acquire_job)
        self.assertIn('inventory["sources"]', workflow)
        self.assertIn("metadata_file_count", workflow)
        self.assertNotIn("find \"$RUNNER_TEMP/windows-native-source-catalog/metadata\"", workflow)
        artifact_step = workflow.split("- name: Publish inventory, metadata and API index only", 1)[1]
        artifact_step = artifact_step.split("retention-days:", 1)[0]
        self.assertNotIn("windows-native-source-catalog/sources/", artifact_step)

    def test_acquisition_triggers_are_restricted_to_main_push_and_manual_main(self):
        workflow = Path(".github/workflows/windows-native-source-catalog.yml").read_text(encoding="utf-8")
        push_trigger = workflow.split("  push:", 1)[1].split("  workflow_dispatch:", 1)[0]
        self.assertIn("branches: [main]", push_trigger)
        acquire_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("if: ${{ github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main') }}", acquire_job)
        self.assertIn("ref: refs/heads/main", acquire_job)
        self.assertNotIn("pull_request_target", workflow)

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
            with patch("scripts.fetch_windows_native_source_catalog.MAX_UNCOMPRESSED_BYTES", 1):
                with self.assertRaises(ValueError):
                    verify_gzip_integrity(path)
            path.write_bytes(path.read_bytes()[:-5])
            with self.assertRaises((EOFError, OSError)):
                verify_gzip_integrity(path)



    @staticmethod
    def _write_tar_gz(path: Path, entries: list[tuple[str, bytes]]) -> None:
        with tarfile.open(path, "w:gz") as archive:
            for name, payload in entries:
                member = tarfile.TarInfo(name)
                member.size = len(payload)
                archive.addfile(member, io.BytesIO(payload))

    def test_source_api_index_records_symbol_paths_without_source_code(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            self._write_tar_gz(archive, [
                ("repo/LICENSE", b"MIT"),
                ("repo/src/cryptography.rs", b"pub unsafe fn CryptProtectData() {}"),
                ("repo/src/job_objects.rs", b"pub fn CreateJobObjectW() {}"),
            ])
            _found, stats = extract_metadata(archive, root / "metadata")
            index = stats["source_api_index"]
            self.assertEqual(index["source_files_scanned"], 2)
            self.assertIn("dpapi", index["capabilities"])
            self.assertIn("CryptProtectData", index["capabilities"]["dpapi"]["symbols"])
            self.assertIn("src/cryptography.rs", index["capabilities"]["dpapi"]["paths"])
            self.assertIn("job-objects", index["capabilities"])
            serialized = json.dumps(index)
            self.assertNotIn("pub unsafe fn", serialized)
            self.assertNotIn("pub fn CreateJobObjectW", serialized)

    def test_acquisition_catalog_contains_only_two_selected_windows_archives(self):
        catalog = json.loads(
            Path("experiments/windows-native-source-catalog/catalog.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            {item["repository"] for item in catalog["sources"]},
            {"microsoft/windows-rs", "microsoft/win32metadata"},
        )
        self.assertEqual(len(catalog["sources"]), 2)
        self.assertEqual(
            {item["repository"] for item in catalog["deferred_sources"]},
            {
                "microsoft/WindowsAppSDK",
                "microsoft/WindowsAppSDK-Samples",
                "microsoft/Windows-classic-samples",
                "microsoft/CsWin32",
            },
        )

    def test_unsafe_source_path_marks_api_index_incomplete(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            self._write_tar_gz(archive, [("repo/aux.h", b"CryptProtectData")])
            _found, stats = extract_metadata(archive, root / "metadata")
            index = stats["source_api_index"]
            self.assertEqual(index["source_scan_rejected_path_count"], 1)
            self.assertTrue(index["source_scan_truncated"])

    def test_source_api_index_decodes_utf16_and_matches_whole_symbols(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            self._write_tar_gz(archive, [
                ("repo/src/utf16.rs", "pub unsafe fn CryptProtectData() {}".encode("utf-16")),
                ("repo/src/exact.rs", b"CreateJobObjectW(NULL, NULL); WinUsb_Initialize(handle, &interface);"),
                ("repo/src/false-positive.rs", b"NotCreateJobObjectWExtra; WinUsb_InitializeExtra;"),
            ])
            _found, stats = extract_metadata(archive, root / "metadata")
            index = stats["source_api_index"]
            self.assertEqual(index["source_files_scanned"], 3)
            self.assertIn("CryptProtectData", index["capabilities"]["dpapi"]["symbols"])
            self.assertIn("job-objects", index["capabilities"])
            self.assertIn("device-ble-usb", index["capabilities"])
            self.assertEqual(index["capabilities"]["job-objects"]["paths"], ["src/exact.rs"])
            self.assertEqual(index["capabilities"]["device-ble-usb"]["paths"], ["src/exact.rs"])
            self.assertFalse(index["source_scan_truncated"])

    def test_source_api_index_marks_undecodable_source_as_incomplete(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            self._write_tar_gz(archive, [("repo/src/unknown.rs", bytes([0x81]))])
            _found, stats = extract_metadata(archive, root / "metadata")
            index = stats["source_api_index"]
            self.assertEqual(index["source_scan_undecodable_count"], 1)
            self.assertTrue(index["source_scan_truncated"])
            self.assertEqual(index["source_scan_undecodable_count"], 1)

    def test_source_api_index_reports_oversize_scan_truncation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            self._write_tar_gz(archive, [
                ("repo/src/cryptography.rs", b"CryptProtectData"),
            ])
            with patch("scripts.fetch_windows_native_source_catalog.MAX_SOURCE_FILE_BYTES", 1):
                _found, stats = extract_metadata(archive, root / "metadata")
            index = stats["source_api_index"]
            self.assertTrue(index["source_scan_truncated"])
            self.assertEqual(index["source_scan_oversize_count"], 1)
            self.assertEqual(index["source_files_scanned"], 0)

    def test_source_api_index_report_contains_only_provenance_and_symbol_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_source_api_index(
                root,
                [{
                    "repository": "microsoft/windows-rs",
                    "commit_sha": "a" * 40,
                    "archive_sha256": "b" * 64,
                    "source_api_index": {
                        "source_file_candidates": 1,
                        "source_files_scanned": 1,
                        "source_scan_bytes": 20,
                        "source_scan_oversize_count": 0,
                        "source_scan_undecodable_count": 0,
                        "source_scan_truncated": False,
                        "capabilities": {
                            "dpapi": {
                                "symbols": ["CryptProtectData"],
                                "paths": ["src/cryptography.rs"],
                                "path_count": 1,
                                "paths_truncated": False,
                            }
                        },
                    },
                }],
                [],
            )
            report = json.loads((root / "source-api-index.json").read_text(encoding="utf-8"))
            markdown = (root / "source-api-index.md").read_text(encoding="utf-8")
            self.assertFalse(report["source_code_excerpts_published"])
            self.assertFalse(report["source_archives_published"])
            self.assertIn("CryptProtectData", markdown)
            self.assertIn("src/cryptography.rs", markdown)
            self.assertNotIn("pub unsafe fn", markdown)

    def test_metadata_extraction_is_bounded_hidden_file_aware_and_replaces_atomically(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            destination = root / "metadata" / "repo"
            self._write_tar_gz(archive, [
                ("repo/.github/NOTICE", b"notice"),
                ("repo/Cargo.toml", b"[package]"),
                ("repo/README.md", b"readme"),
            ])
            found, stats = extract_metadata(archive, destination)
            self.assertIn(".github/NOTICE", found["license"])
            self.assertIn("Cargo.toml", found["manifest"])
            self.assertIn("README.md", found["readme"])
            self.assertTrue((destination / ".github" / "NOTICE").is_file())
            self.assertEqual(stats["metadata_file_count"], 3)

            replacement = root / "replacement.tar.gz"
            self._write_tar_gz(replacement, [("repo/pyproject.toml", b"[project]")])
            extract_metadata(replacement, destination)
            self.assertFalse((destination / ".github" / "NOTICE").exists())
            self.assertFalse((destination / "Cargo.toml").exists())
            self.assertTrue((destination / "pyproject.toml").is_file())

    def test_metadata_scan_enforces_member_and_decompressed_byte_limits(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            destination = root / "metadata"
            self._write_tar_gz(archive, [
                ("repo/LICENSE", b"x"),
                ("repo/Cargo.toml", b"y"),
            ])
            with patch("scripts.fetch_windows_native_source_catalog.MAX_SCANNED_MEMBERS", 1):
                with self.assertRaises(ValueError):
                    extract_metadata(archive, destination)
            with patch("scripts.fetch_windows_native_source_catalog.MAX_UNCOMPRESSED_BYTES", 1):
                with self.assertRaises(ValueError):
                    extract_metadata(archive, destination)

    def test_oversized_metadata_is_reported_as_truncated(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "source.tar.gz"
            self._write_tar_gz(archive, [("repo/LICENSE", b"too large")])
            with patch("scripts.fetch_windows_native_source_catalog.MAX_METADATA_FILE_BYTES", 1):
                found, stats = extract_metadata(archive, root / "metadata")
            self.assertEqual(found["license"], [])
            self.assertEqual(stats["metadata_oversize_count"], 1)
            self.assertTrue(stats["license_truncated"])
            self.assertTrue(stats["metadata_truncated"])

if __name__ == "__main__":
    unittest.main()
