import tempfile
import unittest
from pathlib import Path

from scripts.run_unit_tests import TEST_GROUPS, load_test_suite


class UnitTestRunnerTests(unittest.TestCase):
    def test_design_token_compatibility_suite_is_explicitly_required(self):
        self.assertIn(("tests", "test_design_token_validation.py"), TEST_GROUPS)

    def test_empty_test_directory_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(RuntimeError, "No tests discovered"):
                load_test_suite(Path(directory), "test_*.py")


if __name__ == "__main__":
    unittest.main()
