#!/usr/bin/env python3
"""Fail closed on live PR gate requirements, but ignore superseded heads and runs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def validate_live_merge_ref(
    event_head_sha: str,
    event_base_sha: str,
    event_merge_sha: str,
    event_merge_tree_sha: str,
    live_pr: dict[str, Any],
    live_merge_sha: str,
    live_merge_commit: dict[str, Any],
    expected_base_ref: str,
) -> tuple[bool, str | None, str]:
    """Accept a regenerated merge SHA only when it represents the exact tested tree and parents."""
    if not isinstance(live_pr, dict):
        return False, None, "Live PR state is not an object"
    live_head = live_pr.get("head")
    live_head_sha = live_head.get("sha") if isinstance(live_head, dict) else None
    if not isinstance(live_head_sha, str) or not live_head_sha:
        return False, None, "Live PR state has no head SHA"
    if live_head_sha != event_head_sha:
        return True, None, f"Superseded PR head {event_head_sha}; current head is {live_head_sha}"

    live_base = live_pr.get("base")
    live_base_ref = live_base.get("ref") if isinstance(live_base, dict) else None
    if not isinstance(live_base_ref, str) or live_base_ref != expected_base_ref:
        return False, None, "Live PR base branch changed after this PR Gate event"

    expected_shas = (event_head_sha, event_base_sha, event_merge_sha, event_merge_tree_sha, live_merge_sha)
    if any(
        not isinstance(value, str)
        or len(value) != 40
        or any(character not in "0123456789abcdef" for character in value.lower())
        for value in expected_shas
    ):
        return False, None, "Event or live merge SHA is missing or malformed"
    if not isinstance(live_merge_commit, dict):
        return False, None, "Live merge commit is not an object"
    if live_merge_commit.get("sha") != live_merge_sha:
        return False, None, "Live merge ref and fetched commit SHA do not match"

    tree = live_merge_commit.get("tree")
    live_tree_sha = tree.get("sha") if isinstance(tree, dict) else None
    if live_tree_sha != event_merge_tree_sha:
        return False, None, "Live merge tree differs from the tree validated by this run"

    parents = live_merge_commit.get("parents")
    if not isinstance(parents, list) or len(parents) != 2:
        return False, None, "Live merge commit must have exactly two parents"
    parent_shas = [
        parent.get("sha") for parent in parents if isinstance(parent, dict)
    ]
    if len(parent_shas) != 2 or any(
        not isinstance(parent_sha, str)
        or len(parent_sha) != 40
        or any(character not in "0123456789abcdef" for character in parent_sha.lower())
        for parent_sha in parent_shas
    ):
        return False, None, "Live merge commit has malformed or duplicate parents"
    if len(set(parent_shas)) != 2:
        return False, None, "Live merge commit has malformed or duplicate parents"
    if set(parent_shas) != {event_head_sha, event_base_sha}:
        return False, None, "Live merge commit parents do not match the validated PR head and base"

    return True, live_merge_sha, "Live merge ref matches the tested tree, PR head and base"


def validate_gate(
    event_head_sha: str,
    live_pr: dict[str, Any],
    policy_result: str,
    fast_result: str,
    full_result: str,
    latest_run_id: str | None = None,
    current_run_id: str | None = None,
    latest_run_attempt: str | None = None,
    current_run_attempt: str | None = None,
    run_android: bool = True,
    run_core_lite: bool = True,
    run_desktop: bool = True,
) -> tuple[bool, str]:
    if not isinstance(live_pr, dict):
        return False, "Live PR state is not an object"
    live_head = live_pr.get("head")
    live_head_sha = live_head.get("sha") if isinstance(live_head, dict) else None
    if not isinstance(live_head_sha, str) or not live_head_sha:
        return False, "Live PR state has no head SHA"
    if live_head_sha != event_head_sha:
        return True, f"Superseded PR head {event_head_sha}; current head is {live_head_sha}"

    if (latest_run_id is None) != (current_run_id is None):
        return False, "Latest and current PR Gate run IDs must be supplied together"
    if (latest_run_attempt is None) != (current_run_attempt is None):
        return False, "Latest and current PR Gate run attempts must be supplied together"
    superseded_run = (
        latest_run_id is not None
        and current_run_id is not None
        and (latest_run_id != current_run_id or latest_run_attempt != current_run_attempt)
    )

    labels = live_pr.get("labels")
    if not isinstance(labels, list):
        return False, "Live PR state has no readable labels array"
    full_required = any(
        isinstance(label, dict) and label.get("name") == "full-ci"
        for label in labels
    )
    if superseded_run:
        return False, (
            f"Superseded PR Gate run {current_run_id} attempt {current_run_attempt}; "
            f"latest is {latest_run_id} attempt {latest_run_attempt}"
        )

    if policy_result != "success":
        return False, f"Policy checks did not succeed: {policy_result}"

    affected_components = {
        "Android": run_android,
        "Core Lite": run_core_lite,
        "Desktop": run_desktop,
    }
    if fast_result == "skipped":
        required_components = [name for name, required in affected_components.items() if required]
        if required_components:
            return False, (
                "Fast CI was skipped although changed components require it: "
                + ", ".join(required_components)
            )
        fast_result = "success"
        fast_skip_message = "Fast CI was correctly skipped: no application component is affected"
    else:
        fast_skip_message = None

    if fast_result != "success":
        return False, f"Fast CI did not succeed: {fast_result}"

    if full_required and full_result != "success":
        return False, f"Live PR requires Full CI, but its result is {full_result}"

    if fast_skip_message:
        return True, (
            f"{fast_skip_message}; policy checks and live PR gate requirements passed"
        )
    return True, "Required CI results match the live PR head, latest gate run and label state"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event-head-sha", required=True)
    parser.add_argument("--event-base-sha", required=True)
    parser.add_argument("--expected-base-ref", required=True)
    parser.add_argument("--event-merge-sha", required=True)
    parser.add_argument("--event-merge-tree-sha", required=True)
    parser.add_argument("--live-merge-sha", required=True)
    parser.add_argument("--live-merge-json", required=True, type=Path)
    parser.add_argument("--github-env-file", required=True, type=Path)
    parser.add_argument("--live-pr-json", required=True, type=Path)
    parser.add_argument("--policy-result", required=True)
    parser.add_argument("--fast-result", required=True)
    parser.add_argument("--full-result", required=True)
    parser.add_argument("--latest-run-id")
    parser.add_argument("--current-run-id")
    parser.add_argument("--latest-run-attempt")
    parser.add_argument("--current-run-attempt")
    parser.add_argument("--run-android", choices=("true", "false"), default="true")
    parser.add_argument("--run-core-lite", choices=("true", "false"), default="true")
    parser.add_argument("--run-desktop", choices=("true", "false"), default="true")
    args = parser.parse_args()

    try:
        live_pr = json.loads(args.live_pr_json.read_text(encoding="utf-8"))
        live_merge_commit = json.loads(args.live_merge_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"PR GATE STATE ERROR: {error}", file=sys.stderr)
        return 1

    merge_valid, live_merge_sha, merge_message = validate_live_merge_ref(
        args.event_head_sha,
        args.event_base_sha,
        args.event_merge_sha,
        args.event_merge_tree_sha,
        live_pr,
        args.live_merge_sha,
        live_merge_commit,
        args.expected_base_ref,
    )
    status_publishable = True
    if not merge_valid:
        print(merge_message, file=sys.stderr)
        args.github_env_file.open("a", encoding="utf-8").write("PR_GATE_STATUS_PUBLISHABLE=true\n")
        return 1
    if live_merge_sha:
        with args.github_env_file.open("a", encoding="utf-8") as environment:
            environment.write(f"LIVE_MERGE_SHA={live_merge_sha}\n")
    else:
        status_publishable = False

    passed, message = validate_gate(
        args.event_head_sha,
        live_pr,
        args.policy_result,
        args.fast_result,
        args.full_result,
        args.latest_run_id,
        args.current_run_id,
        args.latest_run_attempt,
        args.current_run_attempt,
        args.run_android == "true",
        args.run_core_lite == "true",
        args.run_desktop == "true",
    )
    if message.startswith("Superseded PR Gate run") or message.startswith("Superseded PR head"):
        status_publishable = False
    with args.github_env_file.open("a", encoding="utf-8") as environment:
        environment.write(f"PR_GATE_STATUS_PUBLISHABLE={'true' if status_publishable else 'false'}\n")
    print(message, file=sys.stdout if passed else sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
