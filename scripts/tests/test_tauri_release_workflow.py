from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github/workflows/tauri-release.yml").read_text(encoding="utf-8")
BUILD_JOB, PUBLISH_JOB = WORKFLOW.split("  publish-signed-release:", maxsplit=1)


class TauriReleaseWorkflowTests(unittest.TestCase):
    def test_build_job_has_only_read_permission(self) -> None:
        self.assertIn("permissions:\n  contents: read", WORKFLOW)
        self.assertIn("permissions:\n      contents: read", BUILD_JOB)
        self.assertNotIn("contents: write", BUILD_JOB)
        self.assertNotIn("GH_TOKEN", BUILD_JOB)

    def test_write_permission_and_github_token_are_isolated_to_publish_job(self) -> None:
        self.assertIn("permissions:\n      contents: write", PUBLISH_JOB)
        self.assertIn("GH_TOKEN: ${{ github.token }}", PUBLISH_JOB)
        self.assertNotIn("GH_TOKEN", BUILD_JOB)

    def test_private_signing_material_never_enters_publish_job(self) -> None:
        self.assertIn("TAURI_SIGNING_PRIVATE_KEY: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY }}", BUILD_JOB)
        self.assertIn(
            "TAURI_SIGNING_PRIVATE_KEY_PASSWORD: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY_PASSWORD }}",
            BUILD_JOB,
        )
        self.assertNotIn("TAURI_SIGNING_PRIVATE_KEY", PUBLISH_JOB)

    def test_release_build_is_reproducible_and_main_anchored(self) -> None:
        self.assertIn("runs-on: windows-2025", BUILD_JOB)
        self.assertIn("npm ci --no-audit --no-fund", BUILD_JOB)
        self.assertIn("git merge-base --is-ancestor", BUILD_JOB)
        self.assertIn("persist-credentials: false", BUILD_JOB)

    def test_semver_prereleases_are_published_as_prereleases(self) -> None:
        self.assertIn('tag_version="${GITHUB_REF_NAME#v}"', PUBLISH_JOB)
        self.assertIn('semver_core="${tag_version%%+*}"', PUBLISH_JOB)
        self.assertIn('if [[ "$semver_core" == *-* ]]; then', PUBLISH_JOB)
        self.assertIn("release_args+=(--prerelease)", PUBLISH_JOB)
        self.assertIn('"\${release_args[@]}"', PUBLISH_JOB)

    def test_only_verified_assets_are_uploaded_to_the_publish_job(self) -> None:
        verify = BUILD_JOB.index("Verify the generated bundle against the configured public key")
        upload = BUILD_JOB.index("Upload verified signed updater assets")
        publish = WORKFLOW.index("  publish-signed-release:")
        self.assertLess(verify, upload)
        self.assertLess(upload, publish)
        self.assertIn("actions/upload-artifact@", BUILD_JOB)
        self.assertIn("actions/download-artifact@", PUBLISH_JOB)
        self.assertIn('--repo "$GITHUB_REPOSITORY"', PUBLISH_JOB)


if __name__ == "__main__":
    unittest.main()
