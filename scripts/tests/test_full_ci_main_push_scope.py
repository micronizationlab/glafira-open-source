from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "full-ci.yml"


class FullCIMainPushScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.classifier = cls.workflow.split("  detect-main-changes:\n", 1)[1].split(
            "\n  android-full:\n", 1
        )[0]
        cls.android = cls.workflow.split("  android-full:\n", 1)[1].split(
            "\n  windows-core-desktop-full:\n", 1
        )[0]
        cls.windows = cls.workflow.split("  windows-core-desktop-full:\n", 1)[1]

    def test_only_main_pushes_run_the_component_classifier(self):
        self.assertIn("push:\n    branches: [main]", self.workflow)
        self.assertIn("if: github.event_name == 'push'", self.classifier)
        self.assertIn("scripts/classify_ci_scope.py", self.classifier)
        self.assertIn("github.event.before", self.classifier)
        self.assertIn("github.sha", self.classifier)

    def test_initial_push_fails_closed_to_all_component_builds(self):
        self.assertIn('[[ "$BASE_SHA" =~ ^0{40}$ ]]', self.classifier)
        for output in ("run_android=true", "run_core_lite=true", "run_desktop=true"):
            self.assertIn(output, self.classifier)

    def test_android_full_build_runs_only_when_android_scope_is_selected_on_push(self):
        self.assertIn("needs: detect-main-changes", self.android)
        self.assertIn("needs.detect-main-changes.outputs.run_android == 'true'", self.android)
        self.assertIn("github.event_name != 'push'", self.android)
        self.assertIn("./.github/workflows/android-build.yml", self.android)

    def test_windows_full_build_runs_only_for_core_or_desktop_scope_on_push(self):
        self.assertIn("needs: detect-main-changes", self.windows)
        self.assertIn("needs.detect-main-changes.outputs.run_core_lite == 'true'", self.windows)
        self.assertIn("needs.detect-main-changes.outputs.run_desktop == 'true'", self.windows)
        self.assertIn("./.github/workflows/mother-core-windows.yml", self.windows)

    def test_desktop_only_scope_still_builds_its_core_lite_runtime(self):
        self.assertIn(
            "build_desktop: ${{ github.event_name != 'push' || needs.detect-main-changes.outputs.run_desktop == 'true' }}",
            self.windows,
        )
        self.assertIn("strict_checks: true", self.windows)

    def test_manual_and_reusable_full_ci_keep_the_full_matrix(self):
        self.assertIn("workflow_call:", self.workflow)
        self.assertIn("workflow_dispatch:", self.workflow)
        self.assertIn("github.event_name != 'push'", self.android)
        self.assertIn("github.event_name != 'push'", self.windows)


if __name__ == "__main__":
    unittest.main()
