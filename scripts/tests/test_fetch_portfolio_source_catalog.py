"""Regression tests for portfolio source archive integrity and license metadata."""

from __future__ import annotations

import gzip
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fetch_portfolio_source_catalog as source_catalog


class PortfolioSourceCatalogTests(unittest.TestCase):
    def test_acquisition_runs_only_from_trusted_main_and_prs_receive_no_secret(self) -> None:
        workflow = Path(".github/workflows/portfolio-source-catalog.yml").read_text(encoding="utf-8")
        validation_job = workflow.split("  validate-catalog:", 1)[1].split("  acquire:", 1)[0]
        acquisition_job = workflow.split("  acquire:", 1)[1]
        self.assertIn("if: github.event_name == 'pull_request' || github.event_name == 'workflow_dispatch'", validation_job)
        self.assertIn("if: github.ref == 'refs/heads/main' && github.event_name != 'pull_request'", acquisition_job)
        self.assertIn("guard-non-main-push", workflow)
        self.assertIn("Non-main push/dispatch; source acquisition intentionally skipped.", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("push:", workflow)
        push_trigger = workflow.split("  push:", 1)[1].split("  workflow_dispatch:", 1)[0]
        self.assertIn("branches: [main]", push_trigger)
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("ref: refs/heads/main", acquisition_job)
        self.assertIn("acquisition-selection.json", workflow)
        self.assertNotIn("experiments/portfolio-source-catalog/catalog.json", workflow)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", validation_job)
        self.assertIn('GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES: "1"', acquisition_job)
        self.assertNotIn("GLAFIRA_APPROVED_HTTPS_PROXY", acquisition_job)
        self.assertNotIn("GITHUB_TOKEN", acquisition_job)
        self.assertNotIn("portfolio-source-catalog/sources/", acquisition_job)
        self.assertFalse(Path(".github/workflows/oss-source-portfolio.yml").exists())
        self.assertFalse(Path("scripts/acquire_oss_source_portfolio.py").exists())

    def test_selected_acquisition_manifest_contains_exact_four_runtime_sources(self) -> None:
        manifest = json.loads(
            Path("experiments/portfolio-source-catalog/acquisition-selection.json").read_text(encoding="utf-8")
        )
        self.assertIs(manifest["selection_only"], True)
        self.assertEqual(
            {item["repository"] for item in manifest["sources"]},
            {
                "tauri-apps/tauri",
                "bytecodealliance/wasmtime",
                "modelcontextprotocol/python-sdk",
                "journeyapps/zxing-android-embedded",
            },
        )
        self.assertEqual(len(manifest["sources"]), 4)
        for item in manifest["sources"]:
            self.assertTrue(item["ref"])
            self.assertRegex(item["commit_sha"], r"^[0-9a-f]{40}$")

    def test_selected_tag_must_resolve_to_the_recorded_immutable_sha(self) -> None:
        expected = "a" * 40
        candidate = {"ref": "v1.2.3", "commit_sha": expected}
        with patch.object(
            source_catalog,
            "request_json",
            side_effect=[
                {"ref": "refs/tags/v1.2.3", "object": {"type": "commit", "sha": expected}},
                {"sha": expected, "html_url": "https://github.com/example/repo/commit/" + expected},
            ],
        ) as request:
            branch, ref, sha, commit = source_catalog.resolve_source_revision(
                "example/repo", candidate, {"default_branch": "main"}, "token"
            )
        self.assertEqual((branch, ref, sha), ("main", "v1.2.3", expected))
        self.assertEqual(commit["sha"], expected)
        self.assertEqual(
            [call.args[0] for call in request.call_args_list],
            [
                "https://api.github.com/repos/example/repo/git/ref/tags/v1.2.3",
                "https://api.github.com/repos/example/repo/commits/" + expected,
            ],
        )

    def test_annotated_tag_is_dereferenced_to_the_exact_commit(self) -> None:
        tag_object_sha = "b" * 40
        expected = "a" * 40
        with patch.object(
            source_catalog,
            "request_json",
            side_effect=[
                {"ref": "refs/tags/v1.2.3", "object": {"type": "tag", "sha": tag_object_sha}},
                {"object": {"type": "commit", "sha": expected}},
                {"sha": expected},
            ],
        ):
            _branch, _ref, sha, _commit = source_catalog.resolve_source_revision(
                "example/repo",
                {"ref": "v1.2.3", "commit_sha": expected},
                {"default_branch": "main"},
                "token",
            )
        self.assertEqual(sha, expected)

    def test_branch_ref_and_tag_sha_mismatch_fail_closed(self) -> None:
        candidate = {"ref": "main", "commit_sha": "a" * 40}
        with patch.object(source_catalog, "request_json", side_effect=RuntimeError("Not Found")):
            with self.assertRaisesRegex(RuntimeError, "Not Found"):
                source_catalog.resolve_source_revision(
                    "example/repo", candidate, {"default_branch": "main"}, "token"
                )
        with patch.object(
            source_catalog,
            "request_json",
            return_value={"ref": "refs/tags/v1.2.3", "object": {"type": "commit", "sha": "b" * 40}},
        ):
            with self.assertRaisesRegex(RuntimeError, "immutable SHA mismatch"):
                source_catalog.resolve_source_revision(
                    "example/repo",
                    {"ref": "v1.2.3", "commit_sha": "a" * 40},
                    {"default_branch": "main"},
                    "token",
                )

    def test_unpinned_source_candidate_is_rejected(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "exact tag name"):
            source_catalog.resolve_source_revision(
                "example/repo", {"repository": "example/repo"},
                {"default_branch": "main"}, "token"
            )

    def test_selection_catalog_rejects_any_repository_outside_fixed_allowlist(self) -> None:
        manifest = json.loads(
            Path("experiments/portfolio-source-catalog/acquisition-selection.json").read_text(encoding="utf-8")
        )
        candidates = list(manifest["sources"])
        candidates.append({
            "repository": "example/extra",
            "ref": "v1.0.0",
            "commit_sha": "a" * 40,
        })
        manifest["sources"] = candidates
        with self.assertRaisesRegex(ValueError, "four-repository allowlist"):
            source_catalog.validate_selection_catalog(manifest)

    def test_selection_catalog_rejects_research_inventory(self) -> None:
        with self.assertRaisesRegex(ValueError, "research catalogue"):
            source_catalog.validate_selection_catalog({"sources": []})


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

    def test_proxy_validation_rejects_tls_proxy_and_embedded_credentials(self) -> None:
        self.assertEqual(
            source_catalog.validate_proxy_url("http://proxy.example:8080"),
            "http://proxy.example:8080",
        )
        for proxy in (
            "https://proxy.example:8443",
            "http://user:secret@proxy.example:8080",
            "http://proxy.example:8080/path",
            "http://proxy.example:8080/?token=x",
        ):
            with self.subTest(proxy=proxy), self.assertRaises(ValueError):
                source_catalog.validate_proxy_url(proxy)

    def test_required_proxy_fails_closed_when_missing(self) -> None:
        with patch.dict(os.environ, {"GLAFIRA_REQUIRE_APPROVED_PROXY": "1"}, clear=True):
            with self.assertRaises(RuntimeError):
                source_catalog.build_source_opener()

    def test_direct_public_pinned_source_mode_does_not_use_proxy(self) -> None:
        with patch.dict(
            os.environ,
            {"GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES": "1"},
            clear=True,
        ):
            opener = source_catalog.build_source_opener()
            self.assertIsInstance(opener, urllib.request.OpenerDirector)

    def test_direct_mode_rejects_simultaneous_proxy_configuration(self) -> None:
        with patch.dict(
            os.environ,
            {
                "GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES": "1",
                "GLAFIRA_APPROVED_HTTPS_PROXY": "http://proxy.example:8080",
            },
            clear=True,
        ), self.assertRaisesRegex(RuntimeError, "mutually exclusive"):
            source_catalog.build_source_opener()

    def test_approved_proxy_clears_no_proxy_bypasses(self) -> None:
        with patch.dict(
            os.environ,
            {
                "GLAFIRA_APPROVED_HTTPS_PROXY": "http://proxy.example:8080",
                "GLAFIRA_REQUIRE_APPROVED_PROXY": "1",
                "NO_PROXY": "*",
                "no_proxy": "*",
            },
            clear=True,
        ):
            source_catalog.build_source_opener()
            self.assertEqual(os.environ["NO_PROXY"], "")
            self.assertEqual(os.environ["no_proxy"], "")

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
