import io
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from acquire_android_peripheral_sources import license_paths, read_limited, validate_repository

class AndroidPeripheralSourceAcquisitionTests(unittest.TestCase):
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

    def test_unsafe_archive_path_is_rejected(self):
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("../escape/LICENSE", "bad")
        with self.assertRaises(ValueError):
            license_paths(payload.getvalue())

if __name__ == "__main__":
    unittest.main()
