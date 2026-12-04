#!/usr/bin/env python3
"""Run repository Python test suites and fail closed when a suite discovers zero tests."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The design-token suite is named explicitly so a broad discovery glob cannot
# silently stop collecting it after a path or filename change.
TEST_GROUPS = (
    ("scripts/tests", "test_*.py"),
    ("scripts/bots/tests", "test_*.py"),
    ("tests", "test_design_token_validation.py"),
)


def load_test_suite(start_dir, pattern):
    loader = unittest.TestLoader()
    suite = loader.discover(str(start_dir), pattern=pattern)
    count = suite.countTestCases()
    if count == 0:
        raise RuntimeError(f"No tests discovered in {start_dir} with pattern {pattern}")
    return suite, count


def main():
    runner = unittest.TextTestRunner(verbosity=2)
    total = 0
    for relative_dir, pattern in TEST_GROUPS:
        start_dir = ROOT / relative_dir
        if not start_dir.is_dir():
            raise RuntimeError(f"Required test directory is missing: {start_dir}")
        suite, count = load_test_suite(start_dir, pattern)
        total += count
        print(f"Running {count} test(s) from {relative_dir}/{pattern}", flush=True)
        result = runner.run(suite)
        if not result.wasSuccessful():
            return 1
    print(f"All {total} Python test(s) passed.", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(f"TEST DISCOVERY ERROR: {error}", file=sys.stderr)
        raise SystemExit(2)
