from __future__ import annotations

import base64
import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.create_core_lite_candidate import build_candidate
from scripts.create_core_lite_update_manifest import build_manifest


class CoreLiteUpdateManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "GLAFIRA-Core-Lite"
        (self.source / "_internal").mkdir(parents=True)
        (self.source / "GLAFIRA-Core-Lite.exe").write_bytes(b"core-lite-executable")
        (self.source / "_internal" / "runtime.dll").write_bytes(b"runtime")
        self.artifact = self.root / "GLAFIRA-Core-Lite-windows-x64.zip"
        build_candidate(self.source, "v1.2.3", self.artifact)
        self.signature = Path(str(self.artifact) + ".sig")
        raw_signature = (
            "untrusted comment: signature\n"
            "RWQ-valid-signature\n"
            "trusted comment: timestamp:2026-12-14\tfile:artifact.zip\tversion:1.2.3\n"
            "RWQ-valid-global-signature\n"
        ).encode("utf-8")
        self.signature.write_bytes(base64.b64encode(raw_signature) + b"\n")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_manifest_binds_version_platform_signature_and_immutable_release_urls(self) -> None:
        manifest = build_manifest(
            "v1.2.3",
            "micronizationlab/glafira-open-source",
            self.artifact,
            self.signature,
        )
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["version"], "1.2.3")
        self.assertEqual(manifest["platform"], "windows-x86_64")
        self.assertTrue(manifest["signature_version_bound"])
        self.assertEqual(manifest["sha256"], hashlib.sha256(self.artifact.read_bytes()).hexdigest())
        self.assertEqual(manifest["size_bytes"], self.artifact.stat().st_size)
        self.assertEqual(
            manifest["url"],
            "https://github.com/micronizationlab/glafira-open-source/releases/download/v1.2.3/GLAFIRA-Core-Lite-windows-x64.zip",
        )
        self.assertEqual(
            manifest["signature_url"],
            "https://github.com/micronizationlab/glafira-open-source/releases/download/v1.2.3/GLAFIRA-Core-Lite-windows-x64.zip.sig",
        )

    def test_rejects_invalid_version_repository_and_artifact_name(self) -> None:
        with self.assertRaises(ValueError):
            build_manifest("latest", "micronizationlab/glafira-open-source", self.artifact, self.signature)
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "not-a-repository", self.artifact, self.signature)
        wrong = self.root / "desktop.zip"
        wrong.write_bytes(b"wrong")
        wrong_sig = Path(str(wrong) + ".sig")
        wrong_sig.write_text(self.signature.read_text(encoding="utf-8"), encoding="utf-8")
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", wrong, wrong_sig)

    def test_rejects_missing_assets_mismatched_sidecar_and_wrong_signed_version(self) -> None:
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.root / "other.sig")
        self.signature.write_text("untrusted comment: signature\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)
        wrong_version = (
            "untrusted comment: signature\nRWQ-valid\n"
            "trusted comment: timestamp:2026-12-14\tfile:artifact.zip\tversion:1.2.4\n"
            "RWQ-global\n"
        ).encode("utf-8")
        self.signature.write_bytes(base64.b64encode(wrong_version))
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)
        self.artifact.unlink()
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)

    def test_rejects_non_base64_signature_sidecar(self) -> None:
        self.signature.write_bytes(b"trusted comment: version:1.2.3\\n")
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)

    def test_rejects_archive_with_unmanifested_or_tampered_file(self) -> None:
        tampered = self.root / "tampered"
        with zipfile.ZipFile(self.artifact, "r") as source, zipfile.ZipFile(tampered, "w") as target:
            for info in source.infolist():
                target.writestr(info, source.read(info.filename))
            target.writestr("GLAFIRA-Core-Lite/unexpected.dll", b"unmanifested")
        self.artifact.unlink()
        tampered.replace(self.artifact)
        with self.assertRaises(ValueError):
            build_manifest("1.2.3", "micronizationlab/glafira-open-source", self.artifact, self.signature)


if __name__ == "__main__":
    unittest.main()
