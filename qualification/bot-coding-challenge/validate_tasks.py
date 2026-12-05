"""Validate a JSON array of task records and summarize statuses."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = ("pending", "running", "done", "failed")


class ValidationError(ValueError):
    """Raised when a task document does not match the required shape."""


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
        raw = args.json_file.read_text(encoding="utf-8")
        document = json.loads(raw)
        counts = validate_tasks(document)
    except (OSError, UnicodeError, json.JSONDecodeError, ValidationError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(json.dumps(counts, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
