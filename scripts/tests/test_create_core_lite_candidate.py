from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.create_core_lite_candidate import ARCHIVE_NAME, ARCHIVE_ROOT, build_candidate


class CoreLiteCandidateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "GLAFIRA-Core-Lite"
        (self.source / "_internal").mkdir(parents=True)
        (self.source / "GLAFIRA-Core-Lite.exe").write_bytes(b"core-lite-executable")
        (self.source / "_internal" / "python312.dll").write_bytes(b"python-runtime")
        (self.source / "_internal" / "api" / "module.pyd").parent.mkdir(parents=True)
        (self.source / "_internal" / "api" / "module.pyd").write_bytes(b"native-module")
        self.output = self.root / "out" / "GLAFIRA-Core-Lite-windows-x64.zip"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_archive_contains_versioned_manifest_and_verified_file_hashes(self) -> None:
        manifest = build_candidate(self.source, "v1.2.3", self.output)
        self.assertEqual(manifest["version"], "1.2.3")
        self.assertEqual(manifest["platform"], "windows-x86_64")
        self.assertEqual(manifest["runtime_root"], ARCHIVE_ROOT)
        with zipfile.ZipFile(self.output) as archive:
            names = archive.namelist()
            self.assertIn(f"{ARCHIVE_ROOT}/GLAFIRA-Core-Lite.exe", names)
            self.assertIn(f"{ARCHIVE_ROOT}/_internal/python312.dll", names)
            release = json.loads(archive.read(f"{ARCHIVE_ROOT}/core-lite-release.json"))
            self.assertEqual(release["version"], "1.2.3")
            for item in release["files"]:
                content = archive.read(f"{ARCHIVE_ROOT}/{item['path']}")
                self.assertEqual(hashlib.sha256(content).hexdigest(), item["sha256"])
                self.assertEqual(len(content), item["size_bytes"])

    def test_archive_bytes_are_deterministic_for_identical_inputs(self) -> None:
        first = self.root / "first" / ARCHIVE_NAME
        second = self.root / "second" / ARCHIVE_NAME
        build_candidate(self.source, "1.2.3", first)
        build_candidate(self.source, "1.2.3", second)
        self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_rejects_unexpected_top_level_files_and_empty_executable(self) -> None:
        (self.source / "debug.log").write_text("private diagnostic", encoding="utf-8")
        with self.assertRaises(ValueError):
            build_candidate(self.source, "1.2.3", self.output)
        (self.source / "debug.log").unlink()
        (self.source / "GLAFIRA-Core-Lite.exe").write_bytes(b"")
        with self.assertRaises(ValueError):
            build_candidate(self.source, "1.2.3", self.output)

    def test_rejects_invalid_version_and_missing_runtime(self) -> None:
        with self.assertRaises(ValueError):
            build_candidate(self.source, "latest", self.output)
        (self.source / "_internal" / "python312.dll").unlink()
        (self.source / "_internal" / "api" / "module.pyd").unlink()
        (self.source / "_internal" / "api").rmdir()
        (self.source / "_internal").rmdir()
        with self.assertRaises(ValueError):
            build_candidate(self.source, "1.2.3", self.output)

    def test_preserves_public_pem_runtime_certificates(self) -> None:
        certificate = self.source / "_internal" / "cacert.pem"
        certificate.write_text("public CA bundle", encoding="utf-8")
        build_candidate(self.source, "1.2.3", self.output)
        with zipfile.ZipFile(self.output) as archive:
            self.assertIn(f"{ARCHIVE_ROOT}/_internal/cacert.pem", archive.namelist())

    def test_rejects_private_keys_and_mutable_core_databases(self) -> None:
        for name in ("private-key.pem", "mother-core.sqlite3", "cache.sqlite3", "cache.sqlite-wal", "cache.sqlite3-wal", "cache.sqlite3-shm"):
            target = self.source / "_internal" / name
            target.write_bytes(b"must never be shipped")
            with self.subTest(name=name), self.assertRaises(ValueError):
                build_candidate(self.source, "1.2.3", self.output)
            target.unlink()

    @unittest.skipUnless(hasattr(Path, "symlink_to"), "symlinks are not supported")
    def test_rejects_symlinked_runtime_files(self) -> None:
        target = self.root / "external.dll"
        target.write_bytes(b"outside")
        linked = self.source / "_internal" / "linked.dll"
        try:
            linked.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation is not permitted")
        with self.assertRaises(ValueError):
            build_candidate(self.source, "1.2.3", self.output)


if __name__ == "__main__":
    unittest.main()
