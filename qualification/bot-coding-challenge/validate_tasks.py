"""Validate a JSON array of task records and summarize statuses."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = ("pending", "running", "done", "failed")
MAX_INPUT_BYTES = 1024 * 1024


class ValidationError(ValueError):
    """Raised when a task document does not match the required shape."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build an object while rejecting repeated keys at every nesting level."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValidationError(f"duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def _reject_non_finite_constant(value: str) -> None:
    """Reject JavaScript-style constants that are not valid JSON numbers."""
    raise ValidationError(f"invalid JSON constant: {value}")


def validate_tasks(document: Any) -> dict[str, int]:
    """Validate task records and return deterministic status counts."""
    if not isinstance(document, list):
        raise ValidationError("root must be a JSON array of task records")

    counts = {status: 0 for status in STATUSES}
    seen_ids: set[str] = set()

    for index, record in enumerate(document):
        if not isinstance(record, dict):
            raise ValidationError(f"task at index {index} must be a JSON object")

        if "id" not in record:
            raise ValidationError(f"task at index {index} is missing required field 'id'")
        task_id = record["id"]
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValidationError(
                f"task at index {index} field 'id' must be a non-empty string"
            )
        if task_id in seen_ids:
            raise ValidationError(f"duplicate task id: {task_id!r}")
        seen_ids.add(task_id)

        if "status" not in record:
            raise ValidationError(
                f"task at index {index} is missing required field 'status'"
            )
        status = record["status"]
        if not isinstance(status, str) or status not in STATUSES:
            allowed = ", ".join(STATUSES)
            raise ValidationError(
                f"task at index {index} field 'status' must be one of: {allowed}"
            )
        counts[status] += 1

    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate task records and print counts by status."
    )
    parser.add_argument("json_file", type=Path, help="Path to the task JSON array")
    args = parser.parse_args(argv)

    try:
        # Read at most one byte beyond the limit so a large or concurrently
        # growing file cannot exhaust memory before validation begins.
        with args.json_file.open("rb") as source:
            raw_bytes = source.read(MAX_INPUT_BYTES + 1)
        if len(raw_bytes) > MAX_INPUT_BYTES:
            raise ValidationError(
                f"input file exceeds the {MAX_INPUT_BYTES}-byte limit"
            )
        raw = raw_bytes.decode("utf-8")
        document = json.loads(
            raw,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite_constant,
        )
        counts = validate_tasks(document)
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        RecursionError,
        ValueError,
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(json.dumps(counts, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
