#!/usr/bin/env python3
"""Fail closed when changed active task records declare missing file outputs."""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import PurePosixPath


class OutputValidationError(RuntimeError):
    pass


TASK_DIRECTORY = ".autonomy/tasks/active"
POLICY_PATH = "docs/dependencies/task-output-presence-policy.json"
PATH_PREFIX = r"(?:\.autonomy|\.github|apps|contracts|docs|packages|scripts|schemas|tests)"
PATH_TOKEN = re.compile(
    rf"(?<![A-Za-z0-9_./-])({PATH_PREFIX}(?:/[A-Za-z0-9._-]+)*\.[A-Za-z0-9._-]+)"
)
ROOT_FILE_TOKEN = re.compile(
    r"(?<![A-Za-z0-9_./-])(AGENTS\.md|README\.md|CONTRIBUTING\.md|"
    r"LICENSE(?:\.[A-Za-z0-9._-]+)?|Makefile|Dockerfile|pyproject\.toml)"
)


def _git(root: PurePosixPath | str, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise OutputValidationError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout


def _parse_time(value: str, label: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise OutputValidationError(f"{label} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise OutputValidationError(f"{label} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise OutputValidationError(f"{label} must include a timezone")
    return parsed


def _safe_repo_path(value: str) -> bool:
    if not isinstance(value, str) or not value or value != value.strip():
        return False
    if value.startswith("/") or "\\" in value or any(ch in value for ch in "*?[]"):
        return False
    if value.startswith("./") or "//" in value:
        return False
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts:
        return False
    if any(part in ("", ".", "..") for part in path.parts):
        return False
    return True


def _looks_like_file_path(value: str) -> bool:
    if not _safe_repo_path(value):
        return False
    name = PurePosixPath(value).name
    return "." in name or name in {
        "Makefile",
        "Dockerfile",
        "LICENSE",
        "README",
        "AGENTS",
    }


def _infer_legacy_paths(outputs: object) -> list[str]:
    if not isinstance(outputs, list):
        raise OutputValidationError("legacy task outputs must be an array")
    found: list[str] = []
    for output in outputs:
        if not isinstance(output, str):
            raise OutputValidationError("legacy task outputs must contain strings")
        candidate = output.strip().strip("`'\"")
        if _looks_like_file_path(candidate):
            found.append(candidate)
            continue
        found.extend(PATH_TOKEN.findall(output))
        found.extend(ROOT_FILE_TOKEN.findall(output))
    # Preserve order while avoiding duplicate tokens in prose.
    return list(dict.fromkeys(found))


def _changed_paths(root: str, base: str, head: str) -> set[str]:
    raw = _git(root, "diff", "--no-renames", "--name-only", "-z", f"{base}...{head}")
    return {path for path in raw.split("\0") if path}


def _task_paths(changed: set[str]) -> list[str]:
    prefix = TASK_DIRECTORY + "/"
    return sorted(
        path
        for path in changed
        if path.startswith(prefix) and path.endswith(".json") and "/" not in path[len(prefix):]
    )


def _read_json_at(root: str, revision: str, path: str) -> dict:
    raw = _git(root, "show", f"{revision}:{path}")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise OutputValidationError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise OutputValidationError(f"{path} must contain a JSON object")
    return value


def _tree_entry(root: str, revision: str, path: str) -> tuple[str, str] | None:
    raw = _git(root, "ls-tree", "-z", revision, "--", path)
    if not raw:
        return None
    record = raw.split("\0", 1)[0]
    metadata, separator, _ = record.partition("\t")
    if not separator:
        raise OutputValidationError(f"could not parse Git tree entry for {path}")
    parts = metadata.split()
    if len(parts) != 3:
        raise OutputValidationError(f"could not parse Git tree metadata for {path}")
    return parts[0], parts[1]


def _exists_in_revision(root: str, revision: str, path: str) -> bool:
    result = subprocess.run(
        ["git", "cat-file", "-e", f"{revision}:{path}"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def _matches_any(path: str, patterns: object) -> bool:
    if not isinstance(patterns, list) or any(not isinstance(p, str) for p in patterns):
        raise OutputValidationError("task allowed_paths and forbidden_paths must be string arrays")
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def validate_task_outputs(root: str, base: str, head: str, pr_created_at: str) -> list[str]:
    policy = _read_json_at(root, head, POLICY_PATH)
    enforce_after = _parse_time(policy.get("enforce_after", ""), "policy.enforce_after")
    created_at = _parse_time(pr_created_at, "GitHub PR created_at")
    if policy.get("grandfather_preexisting_prs") is True and created_at < enforce_after:
        return ["PR predates task-output enforcement by GitHub server creation time and is grandfathered."]

    changed = _changed_paths(root, base, head)
    task_files = _task_paths(changed)
    if not task_files:
        return ["No active task records changed; task-output validation is not applicable."]
    if len(task_files) != 1:
        raise OutputValidationError(
            f"expected exactly one changed active task record, found {len(task_files)}"
        )

    task_path = task_files[0]
    if not _exists_in_revision(root, head, task_path):
        raise OutputValidationError(f"changed active task record is missing from PR head: {task_path}")
    task = _read_json_at(root, head, task_path)
    schema_version = task.get("schema_version")
    explicit_field = policy.get("explicit_output_paths_field", "required_output_paths")

    if schema_version == policy.get("new_task_schema_version"):
        outputs = task.get(explicit_field)
        if not isinstance(outputs, list):
            raise OutputValidationError(
                f"{task_path}: schema {schema_version} requires {explicit_field} array"
            )
        if any(not isinstance(path, str) for path in outputs):
            raise OutputValidationError(f"{task_path}: {explicit_field} must contain strings")
        if len(outputs) != len(set(outputs)):
            raise OutputValidationError(f"{task_path}: {explicit_field} contains duplicate paths")
        output_paths = outputs
    elif schema_version in policy.get("legacy_schema_versions", []):
        if policy.get("legacy_output_inference") is not True:
            output_paths = []
        else:
            output_paths = _infer_legacy_paths(task.get("outputs", []))
    else:
        raise OutputValidationError(f"{task_path}: unsupported task schema version {schema_version!r}")

    if not output_paths:
        return [f"{task_path}: no repository file outputs are declared or inferable."]

    allowed = task.get("allowed_paths", [])
    forbidden = task.get("forbidden_paths", [])
    errors: list[str] = []
    for path in output_paths:
        if not _safe_repo_path(path):
            errors.append(f"unsafe repository-relative output path: {path!r}")
            continue
        if not _matches_any(path, allowed):
            errors.append(f"output path is outside task allowed_paths: {path}")
        if _matches_any(path, forbidden):
            errors.append(f"output path matches task forbidden_paths: {path}")

        entry = _tree_entry(root, head, path)
        if entry is None:
            errors.append(f"declared output is missing from PR head tree: {path}")
            continue
        mode, object_type = entry
        if object_type != "blob" or mode not in {"100644", "100755"}:
            errors.append(f"declared output must be a regular file, not mode {mode} type {object_type}: {path}")
            continue
        if not _exists_in_revision(root, base, path) and path not in changed:
            errors.append(f"new output does not appear in the effective PR diff: {path}")

    if errors:
        raise OutputValidationError("\n".join(errors))
    return [f"Verified {len(output_paths)} declared task output file(s) in the PR head tree."]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="Exact pull_request base SHA")
    parser.add_argument("--head", required=True, help="Exact pull_request head SHA")
    parser.add_argument("--pr-created-at", required=True, help="GitHub server pull_request.created_at")
    parser.add_argument("--root", default=".", help="Git repository root")
    args = parser.parse_args()
    try:
        messages = validate_task_outputs(args.root, args.base, args.head, args.pr_created_at)
    except OutputValidationError as exc:
        print(f"TASK OUTPUT VALIDATION FAILED: {exc}", file=sys.stderr)
        return 1
    for message in messages:
        print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
