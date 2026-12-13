import json
import tempfile
import unittest
from pathlib import Path

from scripts.create_tauri_update_manifest import build_manifest


class TauriUpdateManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.artifact = self.root / "GLAFIRA_1.2.3_x64-setup.nsis.zip"
        self.signature = Path(str(self.artifact) + ".sig")
        self.artifact.write_bytes(b"signed bundle")
        self.signature.write_text("untrusted comment: signature\nRWQ-valid-signature", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_manifest_binds_version_platform_asset_and_exact_signature(self):
        manifest = build_manifest("v1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)
        self.assertEqual(manifest["version"], "1.2.3")
        platform = manifest["platforms"]["windows-x86_64"]
        self.assertEqual(platform["signature"], self.signature.read_text(encoding="utf-8").strip())
        self.assertEqual(
            platform["url"],
            "https://github.com/micronizationlab/glafira-open-source/releases/download/v1.2.3/GLAFIRA_1.2.3_x64-setup.nsis.zip",
        )

    def test_rejects_invalid_version_and_repository(self):
        with self.assertRaises(ValueError):
            build_manifest("latest", "micronizationlab/glafira-open-source", self.artifact, self.signature)
        for invalid_version in ("v01.2.3", "v1.2.3-01", "v1.2.3-alpha..beta"):
            with self.subTest(version=invalid_version), self.assertRaises(ValueError):
                build_manifest(invalid_version, "micronizationlab/glafira-open-source", self.artifact, self.signature)
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "not-a-repository", self.artifact, self.signature)

    def test_rejects_missing_or_empty_signed_assets(self):
        self.signature.write_text("", encoding="utf-8")
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)
        self.signature.unlink()
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)

    def test_rejects_non_nsis_artifact_and_mismatched_signature(self):
        wrong = self.root / "GLAFIRA.msi"
        wrong.write_bytes(b"installer")
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", wrong, Path(str(wrong) + ".sig"))
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.root / "other.sig")


if __name__ == "__main__":
    unittest.main()
