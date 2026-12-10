import unittest
from scripts.verify_instrumentation_output import verify_output


class InstrumentationOutputTests(unittest.TestCase):
    def test_accepts_positive_test_count(self):
        self.assertEqual(verify_output("INSTRUMENTATION_CODE: -1\nOK (3 tests)"),
                         (True, "verified 3 executed test(s)"))

    def test_rejects_zero_tests(self):
        self.assertFalse(verify_output("OK (0 tests)")[0])

    def test_rejects_missing_summary(self):
        self.assertFalse(verify_output("INSTRUMENTATION_STATUS_CODE: 0")[0])

    def test_rejects_failure_even_if_success_text_is_present(self):
        self.assertFalse(verify_output("FAILURES!!!\nOK (2 tests)")[0])

    def test_rejects_instrumentation_abort(self):
        self.assertFalse(verify_output("INSTRUMENTATION_FAILED: process crashed")[0])

    def test_rejects_multiple_summaries(self):
        self.assertFalse(verify_output("OK (1 test)\nOK (2 tests)")[0])


if __name__ == "__main__":
    unittest.main()
