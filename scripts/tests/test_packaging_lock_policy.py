from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts import check_licenses


class PackagingLicenseLockTests(unittest.TestCase):
    def test_parser_accepts_exact_pins_and_multiple_sha256_hashes(self) -> None:
        first = "a" * 64
        second = "b" * 64
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "requirements.lock"
            lock.write_text(
                f"demo_pkg==1.2.3 \\\n    --hash=sha256:{first} \\\n    --hash=sha256:{second}\n",
                encoding="utf-8",
            )
            parsed = check_licenses.parse_hash_locked_requirements(lock)
        self.assertEqual(parsed[0]["name"], "demo-pkg")
        self.assertEqual(parsed[0]["version"], "1.2.3")
        self.assertEqual(set(parsed[0]["hashes"]), {first, second})

    def test_parser_rejects_unpinned_and_unhashed_requirements(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "requirements.lock"
            lock.write_text("demo-pkg>=1.2.3\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exact name==version"):
                check_licenses.parse_hash_locked_requirements(lock)
            lock.write_text("demo-pkg==1.2.3\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 hashes"):
                check_licenses.parse_hash_locked_requirements(lock)

    def test_parser_rejects_duplicate_canonical_package_names(self) -> None:
        digest = "a" * 64
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "requirements.lock"
            lock.write_text(
                f"demo_pkg==1.2.3 --hash=sha256:{digest}\n"
                f"demo-pkg==1.2.3 --hash=sha256:{digest}\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate package"):
                check_licenses.parse_hash_locked_requirements(lock)

    def test_lock_requires_exact_ledger_version_license_and_hashes(self) -> None:
        digest = "a" * 64
        lock_text = f"demo_pkg==1.2.3 --hash=sha256:{digest}\n"
        row = {
            "component_id": "pypi:demo_pkg:1.2.3",
            "version_or_commit": "1.2.3",
            "license_spdx": "MIT",
            "license_evidence_url": "https://example.invalid/LICENSE",
            "distribution_mode": "build-time only",
            "sha256_hashes": digest,
        }
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / "requirements.lock"
            lock.write_text(lock_text, encoding="utf-8")
            self.assertEqual(check_licenses.check_packaging_lock([row], lock), [])
            row["sha256_hashes"] = "b" * 64
            self.assertTrue(any("hashes do not match" in error for error in check_licenses.check_packaging_lock([row], lock)))
            row["sha256_hashes"] = digest
            row["version_or_commit"] = "9.9.9"
            self.assertTrue(any("does not match dependency ledger" in error for error in check_licenses.check_packaging_lock([row], lock)))
            row["version_or_commit"] = "1.2.3"
            row["license_spdx"] = ""
            self.assertTrue(any("has no license in dependency ledger" in error for error in check_licenses.check_packaging_lock([row], lock)))
            row["license_spdx"] = "MIT"
            row["license_evidence_url"] = "http://example.invalid/LICENSE"
            self.assertTrue(any("license evidence must be HTTPS" in error for error in check_licenses.check_packaging_lock([row], lock)))
            row["version_or_commit"] = "1.2.3"
            row["license_spdx"] = ""
            self.assertTrue(any("has no license" in error for error in check_licenses.check_packaging_lock([row], lock)))
            row["license_spdx"] = "MIT"
            row["license_evidence_url"] = "http://example.invalid/LICENSE"
            self.assertTrue(any("license evidence must be HTTPS" in error for error in check_licenses.check_packaging_lock([row], lock)))

    def test_repository_packaging_lock_matches_dependency_ledger(self) -> None:
        rows = check_licenses.read_ledger(
            check_licenses.DEPENDENCY_LEDGER,
            check_licenses.REQUIRED_DEPENDENCY,
            "dependency ledger",
        )
        self.assertEqual(check_licenses.check_packaging_lock(rows), [])


if __name__ == "__main__":
    unittest.main()
