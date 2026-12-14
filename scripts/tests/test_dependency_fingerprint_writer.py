from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WRITER = ROOT / "scripts" / "write_dependency_fingerprints.py"
VERIFIER = ROOT / "scripts" / "verify_dependency_fingerprints.py"


class DependencyFingerprintWriterTests(unittest.TestCase):
    def test_writes_exact_sorted_fingerprints_and_verifier_accepts_them(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "gradle").mkdir()
            (root / "app").mkdir()
            verification = b"<verification-metadata />\n"
            lockfile = b"com.example:sample:1.0=debugRuntimeClasspath\n"
            (root / "gradle" / "verification-metadata.xml").write_bytes(verification)
            (root / "app" / "gradle.lockfile").write_bytes(lockfile)

            result = subprocess.run(
                [sys.executable, str(WRITER), "--root", str(root)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            manifest = (root / "gradle" / "dependency-metadata.sha256").read_text(encoding="utf-8")
            self.assertEqual(
                manifest.splitlines(),
                [
                    f"{hashlib.sha256(verification).hexdigest()} gradle/verification-metadata.xml",
                    f"{hashlib.sha256(lockfile).hexdigest()} app/gradle.lockfile",
                ],
            )
            verify = subprocess.run(
                [
                    sys.executable,
                    str(VERIFIER),
                    "--root",
                    str(root),
                    "--manifest",
                    "gradle/dependency-metadata.sha256",
                    "--expected",
                    "gradle/verification-metadata.xml",
                    "--expected",
                    "app/gradle.lockfile",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(verify.returncode, 0, verify.stderr)

    def test_missing_lockfile_fails_without_writing_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "gradle").mkdir()
            (root / "gradle" / "verification-metadata.xml").write_text("<metadata/>\n")
            result = subprocess.run(
                [sys.executable, str(WRITER), "--root", str(root)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertFalse((root / "gradle" / "dependency-metadata.sha256").exists())

    def test_manifest_path_cannot_escape_android_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "gradle").mkdir()
            (root / "app").mkdir()
            (root / "gradle" / "verification-metadata.xml").write_text("<metadata/>\n")
            (root / "app" / "gradle.lockfile").write_text("sample\n")
            result = subprocess.run(
                [
                    sys.executable,
                    str(WRITER),
                    "--root",
                    str(root),
                    "--manifest",
                    "../outside.sha256",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertFalse((root.parent / "outside.sha256").exists())


if __name__ == "__main__":
    unittest.main()
