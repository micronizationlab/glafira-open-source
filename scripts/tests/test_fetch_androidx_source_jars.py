import io
import unittest
import tempfile
import zipfile
import urllib.request
from pathlib import Path, PurePosixPath
from unittest.mock import patch

from scripts.fetch_androidx_source_jars import (
    artifact_urls,
    expected_source_checksums,
    coordinate_slug,
    inspect_source_jar,
    AuthenticatedProxyHandler,
    build_opener,
    pom_licenses,
    safe_zip_path,
    validate_coordinate,
    validate_proxy_url,
)


class AndroidXSourceJarTests(unittest.TestCase):
    def test_acquisition_uses_only_trusted_main_and_prs_are_test_only(self):
        workflow = Path(".github/workflows/androidx-source-jars.yml").read_text(encoding="utf-8")
        self.assertIn("if: github.event_name == 'pull_request'", workflow)
        self.assertIn("github.event_name == 'push'", workflow)
        self.assertIn("github.event_name == 'workflow_dispatch'", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertIn("ref: refs/heads/main", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("push:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("ref: refs/heads/main", workflow)
        self.assertIn("GLAFIRA_APPROVED_HTTPS_PROXY", workflow)
        self.assertIn("metadata_file_count", workflow)
        self.assertNotIn('find "$RUNNER_TEMP/androidx-source-jars/metadata" -type f -print -quit | grep -q .', workflow)



    def test_expected_source_checksums_reads_only_committed_gradle_sha256(self):
        with tempfile.TemporaryDirectory() as temporary:
            metadata = Path(temporary) / "verification-metadata.xml"
            metadata.write_text("""<?xml version="1.0"?>
<verification-metadata xmlns="https://schema.gradle.org/dependency-verification">
  <components>
    <component group="androidx.activity" name="activity" version="1.10.1">
      <artifact name="activity-1.10.1-sources.jar">
        <sha256 value="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"/>
      </artifact>
    </component>
  </components>
</verification-metadata>""", encoding="utf-8")
            checksums = expected_source_checksums(metadata)
        self.assertEqual(
            checksums[("androidx.activity", "activity", "1.10.1")],
            "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
        )

    def test_coordinate_url_is_exact_google_maven_path(self):
        source, pom = artifact_urls("androidx.activity", "activity-compose", "1.10.1")
        self.assertEqual(source, "https://dl.google.com/dl/android/maven2/androidx/activity/activity-compose/1.10.1/activity-compose-1.10.1-sources.jar")
        self.assertTrue(pom.endswith("activity-compose-1.10.1.pom"))

    def test_invalid_coordinate_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_coordinate("../evil", "artifact", "1.0")
        with self.assertRaises(ValueError):
            validate_coordinate("androidx.core", "artifact", "../1.0")
        with self.assertRaises(ValueError):
            validate_coordinate("androidx..core", "artifact", "1.0")

    def test_zip_paths_reject_posix_and_windows_traversal(self):
        self.assertEqual(safe_zip_path("META-INF/LICENSE"), PurePosixPath("META-INF/LICENSE"))
        for unsafe in (
            "../escape/LICENSE", "/absolute/LICENSE", r"..\escape\LICENSE",
            r"C:\escape\LICENSE", "CON/LICENSE", "META-INF/NOTICE.",
            "META-INF/NOTICE ", "a\x00b",
        ):
            with self.subTest(path=unsafe):
                self.assertIsNone(safe_zip_path(unsafe))

    def test_catalog_contains_only_exact_androidx_coordinates_in_current_lockfile(self):
        import json
        catalog = json.loads(
            Path("experiments/androidx-source-jars/catalog.json").read_text(encoding="utf-8")
        )
        lockfile = Path("apps/android/app/gradle.lockfile").read_text(encoding="utf-8")
        self.assertEqual(len(catalog["artifacts"]), 15)
        for item in catalog["artifacts"]:
            coordinate = f"{item['group']}:{item['artifact']}:{item['version']}"
            self.assertIn(coordinate + "=", lockfile)
        forbidden = {"androidx.work", "androidx.room", "androidx.camera", "androidx.biometric", "androidx.datastore", "androidx.health.connect"}
        self.assertFalse(forbidden.intersection(item["group"] for item in catalog["artifacts"]))

    def test_coordinate_slug_is_collision_free_for_distinct_maven_coordinates(self):
        first = coordinate_slug("a.b_c", "artifact", "1.0")
        second = coordinate_slug("a_b.c", "artifact", "1.0")
        self.assertNotEqual(first, second)
        self.assertEqual(first, coordinate_slug("a.b_c", "artifact", "1.0"))

    def test_oversized_license_is_counted_and_marks_truncation(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "oversized-license.jar"
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("LICENSE", "12345")
            with patch("scripts.fetch_androidx_source_jars.MAX_METADATA_FILE_BYTES", 4):
                result = inspect_source_jar(source)
        self.assertEqual(result["license_candidate_count"], 1)
        self.assertEqual(result["license_oversize_count"], 1)
        self.assertTrue(result["license_truncated"])
        self.assertEqual(result["metadata_file_count"], 0)

    def test_duplicate_zip_names_are_rejected_before_metadata_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "duplicate.jar"
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("LICENSE", "first")
                with self.assertWarns(UserWarning):
                    archive.writestr("LICENSE", "second")
            with self.assertRaisesRegex(ValueError, "duplicate ZIP entry"):
                inspect_source_jar(source, Path(temporary) / "metadata")

    def test_casefolded_or_unicode_normalized_zip_path_collisions_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "collision.jar"
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("META-INF/LICENSE", "first")
                archive.writestr("meta-inf/license", "second")
            with self.assertRaisesRegex(ValueError, "colliding normalized ZIP paths"):
                inspect_source_jar(source)

    def test_pom_license_declarations_are_parsed(self):
        pom = b"""<project xmlns="http://maven.apache.org/POM/4.0.0"><licenses><license><name>Apache License, Version 2.0</name><url>https://www.apache.org/licenses/LICENSE-2.0</url></license></licenses></project>"""
        result = pom_licenses(pom)
        self.assertEqual(result[0]["name"], "Apache License, Version 2.0")

    def test_source_jar_license_files_are_extracted_with_digests(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.jar"
            destination = root / "metadata"
            with zipfile.ZipFile(source, "w") as archive:
                archive.writestr("LICENSE", "Apache License, Version 2.0")
                archive.writestr("META-INF/NOTICE", "Third-party notices")
                archive.writestr("src/example/Thing.kt", "package example")
            result = inspect_source_jar(source, destination)
            self.assertEqual(result["license_candidate_count"], 2)
            self.assertFalse(result["license_truncated"])
            self.assertEqual(len(result["license_file_digests"]), 2)
            self.assertTrue((destination / "LICENSE").is_file())
            self.assertTrue((destination / "META-INF/NOTICE").is_file())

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

    def test_proxy_requirement_fails_closed(self):
        with patch.dict("os.environ", {"GLAFIRA_REQUIRE_APPROVED_PROXY": "1"}, clear=True):
            with self.assertRaises(RuntimeError):
                build_opener()


    def test_direct_download_mode_does_not_require_proxy(self):
        with patch.dict("os.environ", {}, clear=True):
            opener = build_opener()
            self.assertIsInstance(opener, urllib.request.OpenerDirector)

    def test_workflow_skips_non_main_pushes_without_exposing_proxy_secret(self):
        workflow = Path(".github/workflows/androidx-source-jars.yml").read_text(encoding="utf-8")
        tests_job = workflow.split("  tests:", 1)[1].split("  guard-non-main-push:", 1)[0]
        guard_job = workflow.split("  guard-non-main-push:", 1)[1].split("  acquisition-preflight:", 1)[0]
        acquire_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("guard-non-main-push", workflow)
        self.assertIn("github.ref != 'refs/heads/main'", guard_job)
        preflight_job = workflow.split("  acquisition-preflight:", 1)[1].split("  acquire:", 1)[0]
        self.assertIn("if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request'", preflight_job)
        self.assertIn("if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request'", acquire_job)
        self.assertIn("github.event_name == 'workflow_dispatch'", workflow)
        self.assertIn("ref: refs/heads/main", acquire_job)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", tests_job)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", guard_job)
        self.assertIn("GLAFIRA_APPROVED_HTTPS_PROXY", acquire_job)
        self.assertEqual(workflow.count("runs-on: ubuntu-latest"), 4)

if __name__ == "__main__":
    unittest.main()
