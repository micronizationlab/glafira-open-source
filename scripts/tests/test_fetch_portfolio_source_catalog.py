"""Regression tests for portfolio source archive integrity and license metadata."""

from __future__ import annotations

import gzip
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fetch_portfolio_source_catalog as source_catalog


class PortfolioSourceCatalogTests(unittest.TestCase):
    def test_authenticated_api_redirect_rejects_cross_origin(self) -> None:
        handler = source_catalog.SameOriginRedirectHandler()
        request = urllib.request.Request("https://api.github.com/repos/example/project")
        with self.assertRaises(urllib.error.HTTPError):
            handler.redirect_request(
                request, None, 302, "Found", {}, "https://attacker.example/collect"
            )

    def test_authenticated_api_request_rejects_non_api_origin_before_network(self) -> None:
        with self.assertRaises(ValueError):
            source_catalog.request_bytes("https://attacker.example/collect", token="test-token")

    def test_notice_variants_are_license_metadata(self) -> None:
        for name in ("NOTICE", "NOTICE.txt", "NOTICE-THIRD-PARTY", "COPYING.LESSER", "LICENSE-MIT"):
            with self.subTest(name=name):
                self.assertTrue(source_catalog.is_license_file(name))

    def test_unrelated_notice_prefix_is_not_license_metadata(self) -> None:
        self.assertFalse(source_catalog.is_license_file("NOTICED.md"))

    def test_root_license_is_prioritized_before_nested_manifests(self) -> None:
        root_license = source_catalog.tarfile.TarInfo("repo/LICENSE")
        nested_manifest = source_catalog.tarfile.TarInfo("repo/packages/a/package.json")
        self.assertLess(
            source_catalog.metadata_member_priority(root_license),
            source_catalog.metadata_member_priority(nested_manifest),
        )


    def test_root_manifest_is_prioritized_before_nested_vendored_license(self) -> None:
        root_manifest = source_catalog.tarfile.TarInfo("repo/Cargo.lock")
        nested_license = source_catalog.tarfile.TarInfo("repo/vendor/example/LICENSE")
        self.assertLess(
            source_catalog.metadata_member_priority(root_manifest),
            source_catalog.metadata_member_priority(nested_license),
        )

    def test_first_level_manifest_is_prioritized_before_deep_license(self) -> None:
        first_level_manifest = source_catalog.tarfile.TarInfo("repo/packages/plugin/package.json")
        deep_license = source_catalog.tarfile.TarInfo("repo/vendor/deep/component/LICENSE")
        self.assertLess(
            source_catalog.metadata_member_priority(first_level_manifest),
            source_catalog.metadata_member_priority(deep_license),
        )

    def test_gzip_integrity_verifies_complete_stream(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "valid.tar.gz"
            with gzip.open(path, "wb") as stream:
                stream.write(b"GLAFIRA archive integrity fixture")
            source_catalog.verify_gzip_integrity(path)

    def test_truncated_gzip_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "truncated.tar.gz"
            with gzip.open(path, "wb") as stream:
                stream.write(b"GLAFIRA archive integrity fixture")
            path.write_bytes(path.read_bytes()[:-5])
            with self.assertRaises((EOFError, OSError)):
                source_catalog.verify_gzip_integrity(path)


if __name__ == "__main__":
    unittest.main()
