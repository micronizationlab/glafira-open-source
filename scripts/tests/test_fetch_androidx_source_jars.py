import io
import unittest
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from unittest.mock import patch

from scripts.fetch_androidx_source_jars import (
    artifact_urls,
    inspect_source_jar,
    build_opener,
    pom_licenses,
    safe_zip_path,
    validate_coordinate,
    validate_proxy_url,
)


class AndroidXSourceJarTests(unittest.TestCase):
    def test_post_merge_acquisition_uses_only_trusted_main(self):
        workflow = Path(".github/workflows/androidx-source-jars.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request_target:" + chr(10) + "    types: [closed]", workflow)
        self.assertIn("github.event.pull_request.merged == true", workflow)
        self.assertIn("github.event.pull_request.base.ref == 'main'", workflow)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", workflow)
        self.assertIn("ref: refs/heads/main", workflow)
        self.assertIn("if: github.event_name != 'pull_request_target'", workflow)

    def test_coordinate_url_is_exact_google_maven_path(self):
        source, pom = artifact_urls("androidx.biometric", "biometric", "1.4.0")
        self.assertEqual(source, "https://dl.google.com/dl/android/maven2/androidx/biometric/biometric/1.4.0/biometric-1.4.0-sources.jar")
        self.assertTrue(pom.endswith("biometric-1.4.0.pom"))

    def test_invalid_coordinate_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_coordinate("../evil", "artifact", "1.0")
        with self.assertRaises(ValueError):
            validate_coordinate("androidx.core", "artifact", "../1.0")
        with self.assertRaises(ValueError):
            validate_coordinate("androidx..core", "artifact", "1.0")

    def test_zip_paths_reject_posix_and_windows_traversal(self):
        self.assertEqual(safe_zip_path("META-INF/LICENSE"), PurePosixPath("META-INF/LICENSE"))
        for unsafe in ("../escape/LICENSE", "/absolute/LICENSE", r"..\escape\LICENSE", r"C:\escape\LICENSE"):
            with self.subTest(path=unsafe):
                self.assertIsNone(safe_zip_path(unsafe))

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

    def test_proxy_validation_rejects_tls_scheme_and_credentials(self):
        self.assertEqual(validate_proxy_url("http://proxy.internal:3128"), "http://proxy.internal:3128")
        for invalid in ("https://proxy.internal:3128", "http://user:pass@proxy.internal:3128"):
            with self.subTest(proxy=invalid), self.assertRaises(ValueError):
                validate_proxy_url(invalid)

    def test_proxy_requirement_fails_closed(self):
        with patch.dict("os.environ", {"GLAFIRA_REQUIRE_APPROVED_PROXY": "1"}, clear=True):
            with self.assertRaises(RuntimeError):
                build_opener()


if __name__ == "__main__":
    unittest.main()
