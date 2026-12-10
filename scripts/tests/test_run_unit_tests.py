import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from scripts import run_unit_tests


class UnitTestRunnerTests(unittest.TestCase):
    def test_design_token_compatibility_suite_is_explicitly_required(self):
        self.assertIn(("tests", "test_design_token_validation.py"), run_unit_tests.TEST_GROUPS)
        self.assertIn(("apps/mother-core/tests", "test_*.py"), run_unit_tests.TEST_GROUPS)

    def test_empty_test_directory_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "No tests discovered"):
                run_unit_tests.load_test_suite(Path(directory), "test_*.py")

    def test_import_error_stops_discovery_before_suite_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            test_file = Path(directory) / "test_broken.py"
            test_file.write_text("def broken(:\n    pass\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Test discovery failed"):
                run_unit_tests.load_test_suite(Path(directory), "test_*.py")

    def test_main_executes_the_design_token_group_listed_in_configuration(self):
        groups = (
            ("scripts/tests", "test_*.py"),
            ("scripts/bots/tests", "test_*.py"),
            ("tests", "test_design_token_validation.py"),
        )
        suites = [object(), object(), object()]
        results = [Mock(wasSuccessful=Mock(return_value=True)) for _ in groups]
        fake_runner = Mock()
        fake_runner.run.side_effect = results

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative_dir, _ in groups:
                (root / relative_dir).mkdir(parents=True)
            with patch.object(run_unit_tests, "TEST_GROUPS", groups), \
                 patch.object(run_unit_tests, "ROOT", root), \
                 patch.object(run_unit_tests, "load_test_suite",
                              side_effect=[(suite, 1) for suite in suites]) as discover, \
                 patch.object(run_unit_tests.sys, "argv", ["unittest", "discover", "-s", "scripts/tests"]), \
                 patch.object(run_unit_tests.unittest, "TextTestRunner", return_value=fake_runner):
                self.assertEqual(run_unit_tests.main(), 0)

        self.assertEqual(discover.call_count, len(groups))
        discover.assert_has_calls([
            call(root / relative_dir, pattern) for relative_dir, pattern in groups
        ])
        self.assertEqual([call.args[0] for call in fake_runner.run.call_args_list], suites)

    def test_main_can_exclude_core_lite_without_parsing_process_arguments(self):
        groups = (("scripts/tests", "test_*.py"), ("apps/mother-core/tests", "test_*.py"))
        suite = object()
        fake_runner = Mock()
        fake_runner.run.return_value = Mock(wasSuccessful=Mock(return_value=True))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts/tests").mkdir(parents=True)
            (root / "apps/mother-core/tests").mkdir(parents=True)
            with patch.object(run_unit_tests, "TEST_GROUPS", groups), \
                 patch.object(run_unit_tests, "ROOT", root), \
                 patch.object(run_unit_tests, "load_test_suite", return_value=(suite, 1)) as discover, \
                 patch.object(run_unit_tests.sys, "argv", ["unittest", "discover", "-s", "scripts/tests"]), \
                 patch.object(run_unit_tests.unittest, "TextTestRunner", return_value=fake_runner):
                self.assertEqual(run_unit_tests.main(exclude_core_lite=True), 0)

        discover.assert_called_once_with(root / "scripts/tests", "test_*.py")

    def test_main_can_run_only_core_lite_without_parsing_process_arguments(self):
        groups = (("scripts/tests", "test_*.py"), ("apps/mother-core/tests", "test_*.py"))
        suite = object()
        fake_runner = Mock()
        fake_runner.run.return_value = Mock(wasSuccessful=Mock(return_value=True))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts/tests").mkdir(parents=True)
            (root / "apps/mother-core/tests").mkdir(parents=True)
            with patch.object(run_unit_tests, "TEST_GROUPS", groups), \
                 patch.object(run_unit_tests, "ROOT", root), \
                 patch.object(run_unit_tests, "load_test_suite", return_value=(suite, 1)) as discover, \
                 patch.object(run_unit_tests.sys, "argv", ["unittest", "discover", "-s", "scripts/tests"]), \
                 patch.object(run_unit_tests.unittest, "TextTestRunner", return_value=fake_runner):
                self.assertEqual(run_unit_tests.main(core_lite_only=True), 0)

        discover.assert_called_once_with(root / "apps/mother-core/tests", "test_*.py")

    def test_core_lite_only_fails_if_required_group_is_missing(self):
        with patch.object(run_unit_tests, "TEST_GROUPS", (("scripts/tests", "test_*.py"),)):
            self.assertEqual(run_unit_tests.main(core_lite_only=True), 2)

    def test_main_runs_later_groups_after_an_earlier_group_fails(self):
        groups = (("first", "test_*.py"), ("second", "test_*.py"))
        suites = [object(), object()]
        results = [
            Mock(wasSuccessful=Mock(return_value=False)),
            Mock(wasSuccessful=Mock(return_value=True)),
        ]
        fake_runner = Mock()
        fake_runner.run.side_effect = results

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative_dir, _ in groups:
                (root / relative_dir).mkdir(parents=True)
            with patch.object(run_unit_tests, "TEST_GROUPS", groups), \
                 patch.object(run_unit_tests, "ROOT", root), \
                 patch.object(run_unit_tests, "load_test_suite",
                              side_effect=[(suite, 1) for suite in suites]), \
                 patch.object(run_unit_tests.unittest, "TextTestRunner", return_value=fake_runner):
                self.assertEqual(run_unit_tests.main(), 1)

        self.assertEqual(fake_runner.run.call_count, 2)


if __name__ == "__main__":
    unittest.main()
