from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE_WORKFLOW = (ROOT / ".github/workflows/mother-core-windows.yml").read_text(encoding="utf-8")
RELEASE_WORKFLOW = (ROOT / ".github/workflows/tauri-release.yml").read_text(encoding="utf-8")
BUILD_JOB, PUBLISH_JOB = RELEASE_WORKFLOW.split("  publish-signed-release:", maxsplit=1)


class CoreLiteReleaseWorkflowTests(unittest.TestCase):
    def test_mother_core_workflow_defaults_to_existing_desktop_behavior(self) -> None:
        self.assertEqual(CORE_WORKFLOW.count("build_desktop:"), 2)
        self.assertIn("build_desktop:\n        description:", CORE_WORKFLOW)
        self.assertIn("default: true", CORE_WORKFLOW)
        self.assertIn("if: inputs.build_desktop", CORE_WORKFLOW)
        self.assertIn("name: windows-tauri-desktop", CORE_WORKFLOW)

    def test_protected_release_reuses_core_lite_only_build(self) -> None:
        self.assertIn("  build-core-lite-candidate:", BUILD_JOB)
        self.assertIn("uses: ./.github/workflows/mother-core-windows.yml", BUILD_JOB)
        self.assertIn("build_desktop: false", BUILD_JOB)
        self.assertIn("needs: [release-preflight, build-core-lite-candidate]", BUILD_JOB)
        self.assertIn("  release-preflight:", RELEASE_WORKFLOW)
        self.assertIn("needs: release-preflight", BUILD_JOB)
        self.assertIn("GLAFIRA-Core-Lite-windows-x64", BUILD_JOB)

    def test_candidate_is_signed_and_verified_before_manifest_or_upload(self) -> None:
        sign = BUILD_JOB.index("Sign version-bound Core Lite candidate")
        verify = BUILD_JOB.index("Verify Core Lite signature and signed version")
        manifest = BUILD_JOB.index("Generate Core Lite download manifest")
        upload = BUILD_JOB.index("Upload verified signed updater assets")
        self.assertLess(sign, verify)
        self.assertLess(verify, manifest)
        self.assertLess(manifest, upload)
        self.assertIn("TAURI_SIGNING_PRIVATE_KEY: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY }}", BUILD_JOB)
        self.assertIn("signer sign", BUILD_JOB)
        self.assertIn("--app-version", BUILD_JOB)
        self.assertIn("rsign verify", BUILD_JOB)
        self.assertIn("trusted comment:", BUILD_JOB)
        self.assertIn("FromBase64String", BUILD_JOB)
        self.assertIn("publicKeyRaw", BUILD_JOB)
        self.assertIn("nsis-signature-raw.minisig", BUILD_JOB)
        self.assertIn("signature-raw.minisig", BUILD_JOB)
        self.assertIn("version:$([regex]::Escape($tagVersion))$", BUILD_JOB)

    def test_only_release_publish_job_has_write_permission(self) -> None:
        self.assertIn("permissions:\n      contents: read", BUILD_JOB)
        self.assertNotIn("contents: write", BUILD_JOB)
        self.assertIn("permissions:\n      contents: write", PUBLISH_JOB)
        self.assertNotIn("TAURI_SIGNING_PRIVATE_KEY", PUBLISH_JOB)

    def test_release_publishes_core_lite_assets_without_replacing_desktop_manifest(self) -> None:
        self.assertIn("core-lite-latest.json", BUILD_JOB)
        self.assertIn("GLAFIRA-Core-Lite-windows-x64.zip", PUBLISH_JOB)
        self.assertIn("latest.json", PUBLISH_JOB)
        self.assertIn("Core Lite", PUBLISH_JOB)


if __name__ == "__main__":
    unittest.main()
