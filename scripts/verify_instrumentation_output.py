#!/usr/bin/env python3
"""Validate adb am instrument output and reject zero-test/vacuous success."""
from __future__ import annotations
import argparse
import re
from pathlib import Path

SUCCESS = re.compile(r"^OK \(([1-9][0-9]*) tests?\)$", re.MULTILINE)
FAILURE = re.compile(r"^(?:FAILURES!!!|INSTRUMENTATION_FAILED:|INSTRUMENTATION_ABORTED:)", re.MULTILINE)


def verify_output(content: str) -> tuple[bool, str]:
    if FAILURE.search(content):
        return False, "instrumentation reported a failure or abort"
    matches = SUCCESS.findall(content)
    if not matches:
        return False, "instrumentation did not report a positive executed-test count"
    if len(matches) != 1:
        return False, f"expected exactly one final OK summary, found {len(matches)}"
    return True, f"verified {matches[0]} executed test(s)"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    try:
        content = args.log.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        parser.error(f"cannot read instrumentation log: {exc}")
    passed, message = verify_output(content)
    print(message)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
