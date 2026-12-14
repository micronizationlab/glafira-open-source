#!/usr/bin/env python3
"""Validate every active autonomy task against the repository's Draft 2020-12 schema."""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / ".autonomy" / "tasks" / "schema.json"
ACTIVE_DIR = ROOT / ".autonomy" / "tasks" / "active"


class DuplicateJsonKeyError(ValueError):
    """Raised when a JSON object repeats a key."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateJsonKeyError(f"duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def _load_json(path: Path) -> Any:
    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=_unique_object,
    )


def validate_active_tasks(
    root: Path = ROOT,
    schema_path: Path | None = None,
) -> list[str]:
    """Return deterministic, file-specific validation errors without modifying files."""
    root = Path(root)
    schema_file = Path(schema_path) if schema_path is not None else root / ".autonomy/tasks/schema.json"
    active_dir = root / ".autonomy/tasks/active"
    errors: list[str] = []

    try:
        schema = _load_json(schema_file)
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
    except (OSError, UnicodeError, json.JSONDecodeError, DuplicateJsonKeyError, Exception) as exc:
        return [f".autonomy/tasks/schema.json: invalid Draft 2020-12 schema: {exc}"]

    if not active_dir.is_dir():
        return [".autonomy/tasks/active: required active-task directory is missing"]

    files = sorted(active_dir.glob("*.json"))
    if not files:
        return [".autonomy/tasks/active: no active task JSON files found"]

    seen_ids: dict[str, Path] = {}
    for path in files:
        relative = path.relative_to(root).as_posix()
        try:
            task = _load_json(path)
        except (OSError, UnicodeError, json.JSONDecodeError, DuplicateJsonKeyError) as exc:
            errors.append(f"{relative}: invalid JSON: {exc}")
            continue

        if not isinstance(task, dict):
            errors.append(f"{relative}: task document must be a JSON object")
            continue

        task_id = task.get("task_id")
        if isinstance(task_id, str) and task_id:
            previous = seen_ids.get(task_id)
            if previous is not None:
                errors.append(
                    f"{relative}: duplicate task_id {task_id!r}; also declared in "
                    f"{previous.relative_to(root).as_posix()}"
                )
            else:
                seen_ids[task_id] = path

        for error in sorted(
            validator.iter_errors(task),
            key=lambda item: (list(map(str, item.absolute_path)), item.message),
        ):
            location = ".".join(str(part) for part in error.absolute_path)
            suffix = f" at {location}" if location else ""
            errors.append(f"{relative}{suffix}: {error.message}")

        if task.get("schema_version") == "1.2.0":
            assessment = task.get("reuse_assessment")
            reviewed_at = assessment.get("reviewed_at") if isinstance(assessment, dict) else None
            try:
                parsed_reviewed_at = datetime.fromisoformat(
                    reviewed_at.replace("Z", "+00:00")
                ) if isinstance(reviewed_at, str) else None
            except ValueError:
                parsed_reviewed_at = None
            if parsed_reviewed_at is None or parsed_reviewed_at.tzinfo is None:
                errors.append(
                    f"{relative}: reuse_assessment.reviewed_at must be an ISO-8601 timestamp with timezone"
                )

    return errors


def main() -> int:
    errors = validate_active_tasks()
    if errors:
        print("Active autonomy task validation FAILED:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    count = len(list(ACTIVE_DIR.glob("*.json")))
    print(f"Validated {count} active autonomy task file(s) against Draft 2020-12.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
