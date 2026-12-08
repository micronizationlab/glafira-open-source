#!/usr/bin/env python3
"""Run every required repository Python test suite and fail closed on discovery errors."""
from pathlib import Path
import argparse
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
CORE_SOURCE = ROOT / "apps" / "mother-core" / "src"
if str(CORE_SOURCE) not in sys.path:
    sys.path.insert(0, str(CORE_SOURCE))

# Keep the design-token compatibility suite explicit; broad discovery must not
# silently stop collecting it after a path or filename change.
TEST_GROUPS = (
    ("scripts/tests", "test_*.py"),
    ("scripts/bots/tests", "test_*.py"),
    ("tests", "test_design_token_validation.py"),
    # Include every Mother Core test module so new Core regressions cannot bypass PR Gate.
    ("apps/mother-core/tests", "test_*.py"),
)


def load_test_suite(start_dir, pattern):
    loader = unittest.TestLoader()
    suite = loader.discover(str(start_dir), pattern=pattern)
    if loader.errors:
        details = "\n".join(loader.errors)
        raise RuntimeError(
            f"Test discovery failed in {start_dir} with pattern {pattern}:\n{details}"
        )
    count = suite.countTestCases()
    if count == 0:
        raise RuntimeError(f"No tests discovered in {start_dir} with pattern {pattern}")
    return suite, count


def main(exclude_core_lite=False):
    test_groups = tuple(
        group for group in TEST_GROUPS
        if not (exclude_core_lite and group[0] == "apps/mother-core/tests")
    )

    # Discover every required group before running any tests. This ensures a
    # failure in an early group cannot hide a missing or empty later group.
    discovered = []
    discovery_errors = []
    for relative_dir, pattern in test_groups:
        start_dir = ROOT / relative_dir
        try:
            if not start_dir.is_dir():
                raise RuntimeError(f"Required test directory is missing: {start_dir}")
            suite, count = load_test_suite(start_dir, pattern)
            discovered.append((relative_dir, pattern, suite, count))
        except (ImportError, OSError, RuntimeError) as error:
            discovery_errors.append(f"{relative_dir}/{pattern}: {error}")

    if discovery_errors:
        for error in discovery_errors:
            print(f"TEST DISCOVERY ERROR: {error}", file=sys.stderr)
        return 2

    runner = unittest.TextTestRunner(verbosity=2)
    total = 0
    all_successful = True
    for relative_dir, pattern, suite, count in discovered:
        total += count
        print(f"Running {count} test(s) from {relative_dir}/{pattern}", flush=True)
        result = runner.run(suite)
        all_successful = result.wasSuccessful() and all_successful

    if all_successful:
        print(f"All {total} Python test(s) passed.", flush=True)
        return 0
    print(f"Python test failures detected across {total} test(s).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--exclude-core-lite",
        action="store_true",
        help="Skip Mother Core tests when they are already run by the dedicated Fast CI job.",
    )
    args = parser.parse_args()
    raise SystemExit(main(exclude_core_lite=args.exclude_core_lite))
