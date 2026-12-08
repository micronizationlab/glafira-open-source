import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.verify_dependency_fingerprints import verify_manifest


class DependencyFingerprintTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "npm.lock").write_text("npm graph", encoding="utf-8")
        (self.root / "cargo.lock").write_text("cargo graph", encoding="utf-8")
        self.expected = ["npm.lock", "cargo.lock"]
        self.manifest = self.root / "fingerprints.sha256"
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def digest(self, name):
        return hashlib.sha256((self.root / name).read_bytes()).hexdigest()

    def write_manifest(self, rows=None):
        if rows is None:
            rows = [(self.digest(name), name) for name in self.expected]
        self.manifest.write_text(
            "".join(f"{digest}  {name}\n" for digest, name in rows),
            encoding="utf-8",
        )

    def test_exact_unique_paths_and_hashes_pass(self):
        self.assertEqual(verify_manifest(self.root, self.manifest, self.expected), 2)

    def test_duplicate_path_is_rejected(self):
        digest = self.digest("npm.lock")
        self.write_manifest([(digest, "npm.lock"), (digest, "npm.lock")])
        with self.assertRaisesRegex(ValueError, "Duplicate fingerprint"):
            verify_manifest(self.root, self.manifest, self.expected)

    def test_missing_expected_path_is_rejected(self):
        self.write_manifest([(self.digest("npm.lock"), "npm.lock")])
        with self.assertRaisesRegex(ValueError, "path set mismatch"):
            verify_manifest(self.root, self.manifest, self.expected)

    def test_unexpected_path_is_rejected(self):
        self.write_manifest([
            (self.digest("npm.lock"), "npm.lock"),
            (self.digest("cargo.lock"), "other.lock"),
        ])
        with self.assertRaisesRegex(ValueError, "path set mismatch"):
            verify_manifest(self.root, self.manifest, self.expected)

    def test_changed_file_is_rejected(self):
        (self.root / "cargo.lock").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
            verify_manifest(self.root, self.manifest, self.expected)

    def test_path_escape_is_rejected(self):
        expected = ["npm.lock", "../outside.lock"]
        self.write_manifest([
            (self.digest("npm.lock"), "npm.lock"),
            ("0" * 64, "../outside.lock"),
        ])
        with self.assertRaisesRegex(ValueError, "path escapes root"):
            verify_manifest(self.root, self.manifest, expected)


if __name__ == "__main__":
    unittest.main()
