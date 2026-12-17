from pathlib import Path
import unittest


WORKFLOW = Path(".github/workflows/rust-plugin-host-lockfile-baseline.yml").read_text(
    encoding="utf-8"
)


class RustPluginLockfilePromotionWorkflowTests(unittest.TestCase):
    def test_manual_dispatch_and_marker_gated_push_only(self):
        self.assertIn("workflow_dispatch:", WORKFLOW)
        self.assertIn("push:", WORKFLOW)
        self.assertIn("plugins/rust-wasm-plugin-host-v1-1059", WORKFLOW)
        self.assertIn("if: github.ref == 'refs/heads/main'", WORKFLOW)
        self.assertIn("[promote-rust-plugin-lockfiles]", WORKFLOW)
        self.assertNotIn("\n  pull_request:", WORKFLOW)
        self.assertNotIn("\n  workflow_run:", WORKFLOW)

    def test_read_only_validation_precedes_separate_writer(self):
        self.assertIn("validate-candidate:", WORKFLOW)
        self.assertIn("promote-reviewed-candidate:", WORKFLOW)
        self.assertIn("needs: validate-candidate", WORKFLOW)
        self.assertIn("contents: read", WORKFLOW)
        self.assertIn("contents: write", WORKFLOW)
        self.assertIn("Revalidate live PR and source artifact before write", WORKFLOW)

    def test_exact_artifact_and_path_allowlists(self):
        self.assertIn("GLAFIRA-Rust-Plugin-Host-Cargo-Lock", WORKFLOW)
        self.assertIn("apps/plugin-host-rs/Cargo.toml", WORKFLOW)
        self.assertIn("apps/plugin-host-rs/Cargo.lock", WORKFLOW)
        self.assertIn('test "$(unzip -Z1 "$archive")" = "Cargo.lock"', WORKFLOW)
        self.assertIn("sha256sum --check --status", WORKFLOW)
        self.assertIn("git diff --cached --name-only", WORKFLOW)
        self.assertIn(
            "cargo +1.100.1 metadata --manifest-path apps/plugin-host-rs/Cargo.toml --format-version 1 --locked",
            WORKFLOW,
        )

    def test_signed_commit_targets_only_validated_pr_branch(self):
        self.assertIn(
            'git commit -s -m "chore(plugins): promote reviewed Rust host Cargo.lock"',
            WORKFLOW,
        )
        self.assertIn('git push origin HEAD:"$TARGET_BRANCH"', WORKFLOW)
        self.assertIn("git check-ref-format --branch", WORKFLOW)
        self.assertIn(
            "test \"$(jq -r '.head.sha' \"$RUNNER_TEMP/live-pr.json\")\" = \"$BRANCH_SHA\"",
            WORKFLOW,
        )
        self.assertNotIn("pull_request_target", WORKFLOW)
