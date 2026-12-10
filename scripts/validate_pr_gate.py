#!/usr/bin/env python3
"""Fail closed on live PR gate requirements, but ignore superseded heads and runs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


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
    except (OSError, json.JSONDecodeError) as error:
        print(f"PR GATE STATE ERROR: {error}", file=sys.stderr)
        return 1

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
    print(message, file=sys.stdout if passed else sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
