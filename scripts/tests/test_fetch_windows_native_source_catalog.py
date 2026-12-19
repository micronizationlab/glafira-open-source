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
    acquire_one,
    parse_cargo_license_expression,
    AuthenticatedProxyHandler,
    build_opener,
    extract_metadata,
    metadata_kind,
    metadata_member_priority,
    resolve_source_revision,
    safe_metadata_path,
    verify_archive_checksum,
    verify_gzip_integrity,
    validate_proxy_url,
    validate_selection_catalog,
    write_source_api_index,
)


class WindowsNativeSourceCatalogTests(unittest.TestCase):
    def test_acquisition_catalog_contains_only_five_selected_windows_archives(self):
        catalog = json.loads(
            Path("experiments/windows-native-source-catalog/catalog.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(catalog["sources"]), 5)
        self.assertEqual(
            {item["source_id"] for item in catalog["sources"]},
            {
                "windows-sys-0.52.0",
                "windows-sys-0.59.0",
                "windows-sys-0.61.2",
                "windows-sys-0.101.0",
                "win32metadata-v71.0.52-preview",
            },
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
        self.assertNotIn("windows-sys-0.45.0", {item["source_id"] for item in catalog["sources"]})

    def test_catalog_pins_exact_windows_sys_checksums_and_metadata_release(self):
        catalog = json.loads(
            Path("experiments/windows-native-source-catalog/catalog.json").read_text(encoding="utf-8")
        )
        pins = {
            item["source_id"]: (item["source_type"], item["version"], item.get("archive_sha256"), item.get("commit_sha"))
            for item in catalog["sources"]
        }
        self.assertEqual(
            pins,
            {
                "windows-sys-0.52.0": ("crates_io", "0.52.0", "282be5f36a8ce781fad8c8ae18fa3f9beff57ec1b52cb3de0789201425d9a33d", None),
                "windows-sys-0.59.0": ("crates_io", "0.59.0", "1e38bc4d79ed67fd075bcc251a1c39b32a1776bbe92e5bef1f0bf1f8c531853b", None),
                "windows-sys-0.61.2": ("crates_io", "0.61.2", "ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc", None),
                "windows-sys-0.101.0": ("crates_io", "0.101.0", "eed2df9f5f458664c87437f6758f0d93085b06433bf66b2b84c23c19f3d2012c", None),
                "win32metadata-v71.0.52-preview": ("github", "v71.0.52-preview", None, "91b85c95305645db8495f88c016dde0a1f324aab"),
            },
        )

    def test_selection_validator_rejects_any_unselected_windows_source(self):
        catalog = json.loads(
            Path("experiments/windows-native-source-catalog/catalog.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(validate_selection_catalog(catalog)), 5)
        modified = json.loads(json.dumps(catalog))
        modified["sources"].append({
            "source_id": "windows-sys-0.45.0",
            "source_type": "crates_io",
            "repository": "microsoft/windows-rs",
            "crate": "windows-sys",
            "version": "0.45.0",
            "archive_url": "https://static.crates.io/crates/windows-sys/windows-sys-0.45.0.crate",
            "archive_sha256": "0" * 64,
        })
        with self.assertRaisesRegex(ValueError, "five selected Windows source archives"):
            validate_selection_catalog(modified)

    def test_crates_io_archive_is_checksum_verified_and_license_expression_extracted(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "windows-sys.crate"
            self._write_tar_gz(archive, [
                ("windows-sys-9.9.9/Cargo.toml", b'[package]\nname = "windows-sys"\nversion = "9.9.9"\nlicense = "MIT OR Apache-2.0"\n'),
                ("windows-sys-9.9.9/LICENSE-MIT", b"MIT license"),
                ("windows-sys-9.9.9/src/lib.rs", b"pub fn CryptProtectData() {}"),
            ])
            payload = archive.read_bytes()
            checksum = __import__("hashlib").sha256(payload).hexdigest()
            source_id = "test-windows-sys-9.9.9"
            pin = {
                "repository": "microsoft/windows-rs",
                "crate": "windows-sys",
                "version": "9.9.9",
                "archive_url": "https://static.crates.io/crates/windows-sys/windows-sys-9.9.9.crate",
                "archive_sha256": checksum,
            }

            class FakeResponse:
                def __init__(self, data):
                    self.stream = io.BytesIO(data)
                def read(self, size=-1):
                    return self.stream.read(size)
                def __enter__(self):
                    return self
                def __exit__(self, *_args):
                    return False

            class FakeOpener:
                def open(self, request, timeout):
                    self.url = request.full_url
                    self.timeout = timeout
                    return FakeResponse(payload)

            opener = FakeOpener()
            candidate = {
                "source_id": source_id,
                "source_type": "crates_io",
                "repository": "microsoft/windows-rs",
                "crate": "windows-sys",
                "version": "9.9.9",
                "archive_url": pin["archive_url"],
                "archive_sha256": checksum,
            }
            with patch.dict(
                "scripts.fetch_windows_native_source_catalog.PINNED_CRATE_ARCHIVES",
                {source_id: pin},
            ), patch(
                "scripts.fetch_windows_native_source_catalog.build_opener",
                return_value=opener,
            ):
                result = acquire_one(candidate, root / "output", "unused-token")

            self.assertEqual(opener.url, pin["archive_url"])
            self.assertEqual(result["archive_sha256"], checksum)
            self.assertEqual(result["license_expression"], "MIT OR Apache-2.0")
            self.assertEqual(result["license_status"], "license_file_present_unreviewed")
            self.assertEqual(result["archive_file"], "sources/test-windows-sys-9.9.9.crate")

    def test_cargo_license_expression_parser_rejects_missing_license(self):
        self.assertEqual(
            parse_cargo_license_expression('[package]\nlicense = "MIT OR Apache-2.0"\n'),
            "MIT OR Apache-2.0",
        )
        with self.assertRaisesRegex(ValueError, "no license expression"):
            parse_cargo_license_expression("[package]\nname = \"windows-sys\"\n")

    def test_cargo_lock_archive_checksum_is_verified(self):
        verify_archive_checksum("windows-sys-0.61.2", "a" * 64, "a" * 64)
        with self.assertRaisesRegex(ValueError, "differs from Cargo.lock"):
            verify_archive_checksum("windows-sys-0.61.2", "a" * 64, "b" * 64)

    def test_release_tag_must_resolve_to_exact_pinned_commit(self):
        tag = "v71.0.52-preview"
        sha = "91b85c95305645db8495f88c016dde0a1f324aab"
        with patch(
            "scripts.fetch_windows_native_source_catalog.request_json",
            side_effect=[
                {"ref": f"refs/tags/{tag}", "object": {"type": "commit", "sha": sha}},
                {"sha": sha, "html_url": f"https://github.com/microsoft/win32metadata/commit/{sha}"},
            ],
        ) as request:
            commit = resolve_source_revision(
                "microsoft/win32metadata", {"ref": tag, "commit_sha": sha}, "token"
            )
        self.assertEqual(commit["sha"], sha)
        self.assertEqual(request.call_count, 2)
        self.assertIn(f"/git/ref/tags/{tag}", request.call_args_list[0].args[0])

    def test_tag_or_commit_sha_mismatch_fails_closed(self):
        expected = "91b85c95305645db8495f88c016dde0a1f324aab"
        with patch(
            "scripts.fetch_windows_native_source_catalog.request_json",
            return_value={
                "ref": "refs/tags/v71.0.52-preview",
                "object": {"type": "commit", "sha": "a" * 40},
            },
        ):
            with self.assertRaisesRegex(ValueError, "immutable commit SHA mismatch"):
                resolve_source_revision(
                    "microsoft/win32metadata",
                    {"ref": "v71.0.52-preview", "commit_sha": expected},
                    "token",
                )

    def test_missing_or_unpinned_source_revision_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "fixed allowlist"):
            resolve_source_revision(
                "microsoft/win32metadata", {"ref": "main", "commit_sha": "a" * 40}, "token"
            )
        with self.assertRaisesRegex(ValueError, "fixed allowlist"):
            resolve_source_revision("microsoft/win32metadata", {}, "token")

    def test_acquisition_runs_only_on_trusted_main_push_or_manual_dispatch(self):
        workflow = Path(".github/workflows/windows-native-source-catalog.yml").read_text(encoding="utf-8")
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("if: github.event_name == 'pull_request'", workflow)
        self.assertIn("if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request'", workflow.split("  acquire:", 1)[1])
        self.assertIn("  workflow_dispatch:", workflow.split("on:", 1)[1].split("permissions:", 1)[0])
        self.assertIn("branches: [main]", workflow.split("  push:", 1)[1].split("  workflow_dispatch:", 1)[0])
        self.assertIn("ref: refs/heads/main", workflow)
        self.assertEqual(workflow.count("runs-on: ubuntu-latest"), 2)
        tests_job = workflow.split("  tests:", 1)[1].split("  acquire:", 1)[0]
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", tests_job)
        acquire_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request'", acquire_job)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", workflow)
        self.assertNotIn("GLAFIRA_REQUIRE_APPROVED_PROXY", workflow)
        self.assertIn('GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES: "1"', acquire_job)
        self.assertIn("SHA-256", workflow)
        self.assertIn("source-api-index.json", workflow)
        self.assertIn("source-api-index.md", workflow)
        self.assertIn('inventory["sources"]', workflow)
        self.assertIn("metadata_file_count", workflow)
        self.assertNotIn("find \"$RUNNER_TEMP/windows-native-source-catalog/metadata\"", workflow)
        self.assertIn("Verify exact selected source archives before upload", workflow)
        self.assertIn("expected_ids", workflow)
        self.assertIn("archive_sha256", workflow)
        self.assertIn("hashlib.sha256", workflow)
        artifact_step = workflow.split("- name: Publish verified source archives, inventory, metadata and API index", 1)[1]
        artifact_step = artifact_step.split("retention-days:", 1)[0]
        self.assertIn("windows-native-source-catalog/sources/", artifact_step)
        self.assertIn("if: success()", artifact_step)
        self.assertIn("if-no-files-found: error", artifact_step)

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

    def test_proxy_validation_accepts_plain_token_and_user_password_urls(self):
        for proxy in (
            "http://proxy.internal:3128",
            "http://token@proxy.internal:3128",
            "http://user:pass@proxy.internal:3128",
        ):
            with self.subTest(proxy=proxy):
                self.assertEqual(validate_proxy_url(proxy), proxy)
        with self.assertRaises(ValueError):
            validate_proxy_url("https://proxy.internal:3128")

    def test_proxy_handler_builds_basic_auth_for_token_and_user_password(self):
        for proxy, expected in (
            ("http://token@proxy.internal:3128", "Basic dG9rZW46"),
            ("http://user:pass@proxy.internal:3128", "Basic dXNlcjpwYXNz"),
        ):
            request = urllib.request.Request("https://example.com/")
            handler = AuthenticatedProxyHandler({"https": proxy})
            handler.proxy_open(request, proxy, "https")
            self.assertEqual(request.get_header("Proxy-authorization"), expected)
            self.assertEqual(request._tunnel_host, "example.com")

    def test_direct_public_pinned_source_mode_builds_without_proxy(self):
        with patch.dict("os.environ", {"GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES": "1"}, clear=True):
            opener = build_opener()
            self.assertIsInstance(opener, urllib.request.OpenerDirector)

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
                    "source_id": "windows-sys-0.61.2",
                    "source_type": "crates_io",
                    "repository": "microsoft/windows-rs",
                    "source_ref": "0.61.2",
                    "version": "0.61.2",
                    "commit_sha": None,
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
            self.assertEqual(report["repositories"][0]["source_id"], "windows-sys-0.61.2")
            self.assertEqual(report["capabilities"][0]["source_ids"], ["windows-sys-0.61.2"])
            self.assertIn("windows-sys-0.61.2", markdown)
            self.assertIn("CryptProtectData", markdown)
            self.assertIn("src/cryptography.rs", markdown)
            self.assertNotIn("pub unsafe fn", markdown)

    def test_source_api_index_is_incomplete_when_a_selected_archive_has_no_scanned_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            write_source_api_index(
                root,
                [{
                    "source_id": "windows-sys-0.61.2",
                    "source_type": "crates_io",
                    "repository": "microsoft/windows-rs",
                    "source_ref": "0.61.2",
                    "version": "0.61.2",
                    "commit_sha": None,
                    "archive_sha256": "b" * 64,
                    "metadata_truncated": False,
                    "license_truncated": False,
                    "manifest_truncated": False,
                    "source_api_index": {
                        "source_file_candidates": 0,
                        "source_files_scanned": 0,
                        "source_scan_truncated": False,
                        "capabilities": {},
                    },
                }],
                [],
            )
            report = json.loads((root / "source-api-index.json").read_text(encoding="utf-8"))
            self.assertFalse(report["analysis_complete"])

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
