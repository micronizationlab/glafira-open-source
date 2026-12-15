#!/usr/bin/env python3
"""Enforce a committed reuse-first preflight before implementation changes."""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any


POLICY_PATH = "docs/dependencies/reuse-first-policy.json"


class ReuseFirstError(RuntimeError):
    pass


def _git(root: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ReuseFirstError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout.strip()


def _parse_time(value: str, label: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as error:
        raise ReuseFirstError(f"{label} must be an ISO-8601 timestamp with timezone") from error
    if parsed.tzinfo is None:
        raise ReuseFirstError(f"{label} must include a timezone")
    return parsed


def _version_tuple(value: str, label: str) -> tuple[int, int, int]:
    if not isinstance(value, str):
        raise ReuseFirstError(f"{label} must be a semantic version")
    parts = value.split(".")
    if len(parts) != 3 or any(not part.isdigit() for part in parts):
        raise ReuseFirstError(f"{label} must be a semantic version")
    return tuple(int(part) for part in parts)


def _matches(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def _matches_policy(path: str, patterns: list[str]) -> bool:
    """Match policy globs for both root-level and nested manifests."""
    return any(
        fnmatch.fnmatchcase(path, pattern)
        or (pattern.startswith("**/") and fnmatch.fnmatchcase(path, pattern[3:]))
        for pattern in patterns
    )


def _under_any_root(path: str, roots: list[str]) -> bool:
    return any(path.startswith(root) for root in roots)


def _excluded_from_application_source(path: str, policy: dict[str, Any]) -> bool:
    roots = policy.get("excluded_from_application_source", [])
    if _under_any_root(path, roots):
        return True
    parts = Path(path).parts
    if any(part in {"test", "tests", "__tests__"} for part in parts):
        return True
    suffixes = policy.get("documentation_extensions", [".md", ".rst"])
    return Path(path).suffix.lower() in suffixes


def _requires_task(path: str, policy: dict[str, Any], *, include_runtime_config: bool) -> bool:
    # Dependency declarations and lockfiles are always risk-bearing, even if
    # located beneath scripts/ or a test directory.
    dependency_globs = policy.get("dependency_globs", [])
    if _matches_policy(path, dependency_globs):
        return True

    if _under_any_root(path, policy.get("contract_roots", [])):
        return not _excluded_from_application_source(path, policy)

    if include_runtime_config and (_matches_policy(path, policy.get("runtime_config_globs", [])) or any(part in {"config", "configs", "deploy", "infra"} for part in Path(path).parts[:-1])):
        return not _excluded_from_application_source(path, policy)

    if _excluded_from_application_source(path, policy):
        return False
    return (
        _under_any_root(path, policy.get("application_code_roots", []))
        and Path(path).suffix.lower() in policy.get("application_code_extensions", [])
    )


def _json_at(root: Path, revision: str, path: str) -> dict[str, Any]:
    raw = _git(root, "show", f"{revision}:{path}")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ReuseFirstError(f"{path} is invalid JSON at {revision}") from error
    if not isinstance(value, dict):
        raise ReuseFirstError(f"{path} must contain a JSON object")
    return value


def _changed_paths(root: Path, parent: str, commit: str) -> list[str]:
    output = _git(root, "diff", "--name-only", parent, commit)
    return [line for line in output.splitlines() if line]


def validate_reuse_first(root: Path, base: str, head: str, pr_created_at: str | None = None) -> list[str]:
    root = root.resolve()
    base_sha = _git(root, "rev-parse", base)
    head_sha = _git(root, "rev-parse", head)

    policy_exists = subprocess.run(
        ["git", "cat-file", "-e", f"{base_sha}:{POLICY_PATH}"],
        cwd=root,
        capture_output=True,
        check=False,
    ).returncode == 0
    if not policy_exists:
        return ["Reuse-first enforcement is not active on this base; rollout PR is grandfathered."]

    policy = _json_at(root, base_sha, POLICY_PATH)
    required_version = policy.get("required_task_schema_version", "1.3.0")
    preflight_globs = policy.get("preflight_globs", [])
    task_policy = policy.get("task_required", {})
    preflight_policy = policy.get("preflight_required", {})
    task_glob = policy.get("task_file_glob", ".autonomy/tasks/active/*.json")
    if (
        not isinstance(preflight_globs, list)
        or not isinstance(task_policy, dict)
        or not isinstance(preflight_policy, dict)
    ):
        raise ReuseFirstError("reuse-first policy categories must be objects and preflight_globs must be an array")

    commits = _git(root, "rev-list", "--reverse", "--no-merges", f"{base_sha}..{head_sha}").splitlines()
    if not commits:
        return ["No implementation commits to validate."]

    enforce_after = _parse_time(policy.get("enforce_after", ""), "policy.enforce_after")
    if pr_created_at is None:
        raise ReuseFirstError("trusted GitHub PR created_at timestamp is required for rollout grandfathering")
    pr_creation_time = _parse_time(pr_created_at, "GitHub PR created_at")
    if pr_creation_time < enforce_after:
        return ["PR predates reuse-first enforcement by GitHub server creation time and is grandfathered."]

    changed = _git(root, "diff", "--name-only", f"{base_sha}...{head_sha}").splitlines()
    changed = [path for path in changed if path]

    # During the policy-migration PR itself, the trusted base still has the
    # v1 implementation_globs schema. Preserve its stricter enforcement until
    # the v2 category policy is on main; never interpret missing v2 fields as
    # permission to bypass the base policy.
    legacy_policy = "task_required" not in policy or "preflight_required" not in policy
    legacy_globs = policy.get("implementation_globs", []) if legacy_policy else []
    if legacy_policy:
        if not isinstance(legacy_globs, list):
            raise ReuseFirstError("legacy reuse-first implementation_globs must be an array")
        task_required_paths = [path for path in changed if _matches(path, legacy_globs)]
        preflight_required_paths = task_required_paths
    else:
        task_required_paths = [
            path for path in changed
            if _requires_task(path, task_policy, include_runtime_config=True)
        ]
        preflight_required_paths = [
            path for path in changed
            if _requires_task(path, preflight_policy, include_runtime_config=False)
        ]

    if not task_required_paths:
        return ["No task-required paths changed; task JSON and reuse-first preflight are not required."]
    task_files = [path for path in changed if fnmatch.fnmatchcase(path, task_glob)]
    if len(task_files) != 1:
        raise ReuseFirstError(
            f"risk-bearing PR must change exactly one active task JSON; found {len(task_files)}"
        )
    task_path = task_files[0]

    # Runtime-configuration-only PRs need a task contract and path boundaries,
    # but not a separate component-reuse preflight commit.
    if not preflight_required_paths:
        task = _json_at(root, head_sha, task_path)
        actual_version = _version_tuple(task.get("schema_version"), "task.schema_version")
        minimum_version = _version_tuple(required_version, "policy.required_task_schema_version")
        if actual_version < minimum_version:
            raise ReuseFirstError(f"risk-bearing tasks must use schema {required_version} or newer")
        if task.get("task_id") != Path(task_path).stem:
            raise ReuseFirstError("task_id must match the active task filename")
        allowed_paths = task.get("allowed_paths", [])
        forbidden_paths = task.get("forbidden_paths", [])
        if not isinstance(allowed_paths, list) or not isinstance(forbidden_paths, list):
            raise ReuseFirstError("task allowed_paths and forbidden_paths must be arrays")
        uncovered = [path for path in changed if not _matches(path, allowed_paths)]
        forbidden = [path for path in changed if _matches(path, forbidden_paths)]
        if uncovered:
            raise ReuseFirstError("PR changes paths outside allowed_paths: " + ", ".join(uncovered))
        if forbidden:
            raise ReuseFirstError("PR changes forbidden paths: " + ", ".join(forbidden))
        return [
            f"Task contract passed for runtime-configuration-only change: {task_path}.",
            "Separate reuse-first preflight commit is not required for runtime configuration.",
        ]

    implementation_paths = preflight_required_paths
    first_implementation_index: int | None = None
    first_implementation_commit: str | None = None
    first_implementation_paths: list[str] = []
    per_commit_paths: list[list[str]] = []
    for index, commit in enumerate(commits):
        parent = _git(root, "rev-parse", f"{commit}^")
        paths = _changed_paths(root, parent, commit)
        per_commit_paths.append(paths)
        is_preflight_implementation = (
            any(_matches(path, legacy_globs) for path in paths)
            if legacy_policy
            else any(
                _requires_task(path, preflight_policy, include_runtime_config=False)
                for path in paths
            )
        )
        if is_preflight_implementation:
            first_implementation_index = index
            first_implementation_commit = commit
            first_implementation_paths = paths
            break

    if first_implementation_index is None or first_implementation_commit is None:
        raise ReuseFirstError("preflight-required paths exist in the PR diff but no preflight implementation commit was found")

    # Every commit before the first implementation commit must be a preflight-only change.
    preflight_task_seen = False
    for index, paths in enumerate(per_commit_paths[:first_implementation_index]):
        if not paths:
            continue
        invalid = [path for path in paths if not _matches(path, preflight_globs)]
        if invalid:
            raise ReuseFirstError(
                "preflight commit contains implementation or unrelated paths: " + ", ".join(invalid)
            )
        if task_path in paths:
            preflight_task_seen = True
            task_paths_in_commit = [path for path in paths if fnmatch.fnmatchcase(path, task_glob)]
            if task_paths_in_commit != [task_path]:
                raise ReuseFirstError("preflight commit must add exactly one active task JSON")

    if not preflight_task_seen:
        raise ReuseFirstError("task contract was not committed in a preflight-only commit before implementation")

    implementation_commit = first_implementation_commit
    implementation_parent = _git(root, "rev-parse", f"{implementation_commit}^")
    parent_has_task = subprocess.run(
        ["git", "cat-file", "-e", f"{implementation_parent}:{task_path}"],
        cwd=root,
        capture_output=True,
        check=False,
    ).returncode == 0
    if not parent_has_task:
        raise ReuseFirstError("first implementation commit parent does not contain the completed task contract")

    preflight_task = _json_at(root, implementation_parent, task_path)
    final_task = _json_at(root, head_sha, task_path)
    actual_version = _version_tuple(preflight_task.get("schema_version"), "task.schema_version")
    minimum_version = _version_tuple(required_version, "policy.required_task_schema_version")
    if actual_version < minimum_version:
        raise ReuseFirstError(f"new implementation tasks must use schema {required_version} or newer")
    if preflight_task.get("task_id") != Path(task_path).stem:
        raise ReuseFirstError("task_id must match the active task filename")

    assessment = preflight_task.get("reuse_assessment")
    final_assessment = final_task.get("reuse_assessment")
    if not isinstance(assessment, dict):
        raise ReuseFirstError("preflight task is missing reuse_assessment")
    if json.dumps(assessment, sort_keys=True, separators=(",", ":")) != json.dumps(
        final_assessment, sort_keys=True, separators=(",", ":")
    ):
        raise ReuseFirstError("reuse_assessment changed after implementation began")
    if assessment.get("status") != "evaluated":
        raise ReuseFirstError("reuse_assessment.status must be evaluated")
    if assessment.get("reviewed_before_implementation") is not True:
        raise ReuseFirstError("reuse_assessment.reviewed_before_implementation must be true")

    reviewed_at = _parse_time(assessment.get("reviewed_at", ""), "reuse_assessment.reviewed_at")
    implementation_at = _parse_time(
        _git(root, "show", "-s", "--format=%cI", implementation_commit),
        "first implementation commit time",
    )
    if reviewed_at >= implementation_at:
        raise ReuseFirstError("reuse assessment timestamp must precede the first implementation commit")

    decision = assessment.get("decision")
    candidates = assessment.get("external_candidates")
    if not isinstance(candidates, list):
        raise ReuseFirstError("reuse_assessment.external_candidates must be an array")
    selected = [
        candidate for candidate in candidates
        if isinstance(candidate, dict)
        and candidate.get("disposition") == "selected"
        and candidate.get("fit") in {"fit", "partial"}
    ]
    if decision in {"integrate", "adapt"} and not selected:
        raise ReuseFirstError("integrate/adapt decisions require a selected suitable candidate")
    if decision == "custom" and (not candidates or any(
        isinstance(candidate, dict) and candidate.get("disposition") == "selected"
        for candidate in candidates
    )):
        raise ReuseFirstError("custom decisions require rejected/deferred candidates and no selected candidate")
    if decision not in {"integrate", "adapt", "custom"}:
        raise ReuseFirstError("implementation PR reuse decision must be integrate, adapt or custom")

    selected_external = [
        candidate for candidate in selected
        if not str(candidate.get("upstream", "")).startswith("internal:")
    ]
    if selected_external:
        base_glue = _git(
            root,
            "show",
            f"{base_sha}:docs/dependencies/GLUE_PACK_MVP.md",
            check=False,
        )
        preflight_changed = {
            path
            for paths in per_commit_paths[:first_implementation_index]
            for path in paths
        }
        unregistered = [
            candidate for candidate in selected_external
            if candidate.get("name") not in base_glue
            and candidate.get("upstream") not in base_glue
        ]
        if unregistered and "docs/dependencies/GLUE_PACK_MVP.md" not in preflight_changed:
            raise ReuseFirstError(
                "new external selected components must be entered in GLUE_PACK_MVP.md during preflight"
            )

    allowed_paths = preflight_task.get("allowed_paths", [])
    forbidden_paths = preflight_task.get("forbidden_paths", [])
    if not isinstance(allowed_paths, list) or not isinstance(forbidden_paths, list):
        raise ReuseFirstError("task allowed_paths and forbidden_paths must be arrays")
    uncovered = [path for path in changed if not _matches(path, allowed_paths)]
    forbidden = [path for path in changed if _matches(path, forbidden_paths)]
    if uncovered:
        raise ReuseFirstError("PR changes paths outside allowed_paths: " + ", ".join(uncovered))
    if forbidden:
        raise ReuseFirstError("PR changes forbidden paths: " + ", ".join(forbidden))

    return [
        f"Reuse-first preflight passed for {task_path}.",
        f"First implementation commit: {implementation_commit}.",
        f"Validated {len(task_required_paths)} task-required path(s), including {len(preflight_required_paths)} preflight-required path(s)."
    ]


def _matches_any(paths: list[str], patterns: list[str]) -> bool:
    return any(_matches(path, patterns) for path in paths)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="Base branch or commit")
    parser.add_argument("--head", default="HEAD", help="PR head branch or commit")
    parser.add_argument("--root", default=".", help="Git repository root")
    parser.add_argument(
        "--pr-created-at",
        required=True,
        help="GitHub server-provided pull_request.created_at timestamp (ISO-8601)",
    )
    args = parser.parse_args()
    try:
        messages = validate_reuse_first(Path(args.root), args.base, args.head, args.pr_created_at)
    except (OSError, ReuseFirstError) as error:
        print(f"REUSE-FIRST ERROR: {error}", file=sys.stderr)
        return 1
    for message in messages:
        print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
