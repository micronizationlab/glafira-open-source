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



DEFERRED_OUTPUT_TASK_ID = "desktop-lockfile-baseline-513"
DEFERRED_OUTPUT_IDEMPOTENCY_KEY = "desktop-lockfile-baseline-513-v1"
DEFERRED_OUTPUT_PATHS = frozenset(
    {
        "apps/mother-desktop/package-lock.json",
        "apps/mother-desktop/src-tauri/Cargo.lock",
    }
)
DEFERRED_OUTPUT_ARTIFACT = {
    "source_run_id": "49458677017",
    "source_sha": "0678c17a35dd1b8cd4861c89b30048c6322c0fee",
    "source_branch": "fix/desktop-workflow-input-context-2026-12-15",
    "artifact_id": "16841801290",
    "artifact_name": "GLAFIRA-Desktop-Dependency-Lock-Baseline",
    "artifact_digest": "sha256:d21c84612b7d1f6cc24c1fe2f8789095ad9ea2312ec0ccc3f1cbcbc07ed8061c",
    "target_branch": "maintenance/desktop-lockfiles-513",
    "promotion_workflow": ".github/workflows/desktop-lockfile-baseline.yml",
}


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



def _deferred_output_paths(
    root: str,
    base: str,
    head: str,
    task: dict,
    output_paths: list[str],
    allowed: object,
    forbidden: object,
    changed: set[str],
) -> set[str]:
    """Resolve the one base-policy-authorized deferred-output exception.

    The allowlist is read from the PR base, never from the PR head. This
    prevents a PR from adding its own exception and using it immediately.
    """
    base_policy = _read_json_at(root, base, POLICY_PATH)
    entries = base_policy.get("deferred_output_allowlist", [])
    if not isinstance(entries, list):
        raise OutputValidationError("base policy deferred_output_allowlist must be an array")

    task_id = task.get("task_id")
    matches = [
        entry
        for entry in entries
        if isinstance(entry, dict) and entry.get("task_id") == task_id
    ]
    if not matches:
        return set()
    if len(matches) != 1:
        raise OutputValidationError("base policy has duplicate deferred-output entries for this task")

    entry = matches[0]
    if task_id != DEFERRED_OUTPUT_TASK_ID:
        raise OutputValidationError("deferred-output task ID is not approved")
    if task.get("idempotency_key") != DEFERRED_OUTPUT_IDEMPOTENCY_KEY:
        raise OutputValidationError("deferred-output task idempotency_key does not match the approved task")
    if entry.get("idempotency_key") != DEFERRED_OUTPUT_IDEMPOTENCY_KEY:
        raise OutputValidationError("base policy deferred-output idempotency_key is not approved")

    paths = entry.get("paths")
    if not isinstance(paths, list) or any(not isinstance(path, str) for path in paths):
        raise OutputValidationError("base policy deferred-output paths must be a string array")
    if len(paths) != len(set(paths)) or frozenset(paths) != DEFERRED_OUTPUT_PATHS:
        raise OutputValidationError("base policy deferred-output paths do not match the exact approved lockfile set")
    if not DEFERRED_OUTPUT_PATHS.issubset(set(output_paths)):
        raise OutputValidationError("all approved deferred outputs must remain in required_output_paths")

    artifact = entry.get("artifact")
    if not isinstance(artifact, dict):
        raise OutputValidationError("base policy deferred-output artifact metadata is required")
    for key, expected in DEFERRED_OUTPUT_ARTIFACT.items():
        if artifact.get(key) != expected:
            raise OutputValidationError(
                f"base policy deferred-output artifact field {key} does not match the approved artifact"
            )

    deferred: set[str] = set()
    for path in paths:
        if not _safe_repo_path(path):
            raise OutputValidationError(f"unsafe deferred-output path: {path!r}")
        if not _matches_any(path, allowed):
            raise OutputValidationError(f"deferred output is outside task allowed_paths: {path}")
        if _matches_any(path, forbidden):
            raise OutputValidationError(f"deferred output matches task forbidden_paths: {path}")
        if path in changed:
            raise OutputValidationError(f"deferred output must not be manually present in the PR diff: {path}")
        if _exists_in_revision(root, base, path) or _exists_in_revision(root, head, path):
            raise OutputValidationError(f"deferred output must be absent from both base and PR head: {path}")
        deferred.add(path)
    return deferred


def validate_task_outputs(root: str, base: str, head: str, pr_created_at: str) -> list[str]:
    policy = _read_json_at(root, head, POLICY_PATH)
    # Validate the server timestamp, but never let PR age or commit dates bypass
    # the explicit output contract.
    _parse_time(pr_created_at, "GitHub PR created_at")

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

    if schema_version != policy.get("new_task_schema_version"):
        raise OutputValidationError(
            f"{task_path}: changed active task records must migrate to schema "
            f"{policy.get('new_task_schema_version')} with an explicit {explicit_field} array; "
            f"found {schema_version!r}"
        )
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
    if not output_paths:
        return [f"{task_path}: explicitly declares no repository file outputs."]

    allowed = task.get("allowed_paths", [])
    forbidden = task.get("forbidden_paths", [])
    deferred = _deferred_output_paths(
        root, base, head, task, output_paths, allowed, forbidden, changed
    )
    errors: list[str] = []
    for path in output_paths:
        if path in deferred:
            continue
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
    verified = len(output_paths) - len(deferred)
    if deferred:
        return [
            f"Verified {verified} declared task output file(s) in the PR head tree; "
            f"deferred exactly {len(deferred)} output(s) under the base-policy allowlist."
        ]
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
