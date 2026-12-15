#!/usr/bin/env python3
"""Publish required-ci only from trusted default-branch workflow code."""
from __future__ import annotations

import json
from datetime import datetime
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "")
STATUS_CONTEXT = "required-ci"
WORKFLOW_PATH = ".github/workflows/pr-gate.yml"


def gh_json(*args: str) -> Any:
    completed = subprocess.run(
        ["gh", "api", *args],
        check=True,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )
    return json.loads(completed.stdout)


def gh_status(sha: str, state: str, description: str, target_url: str) -> None:
    subprocess.run(
        [
            "gh", "api", "--method", "POST", f"repos/{REPOSITORY}/statuses/{sha}",
            "-f", f"state={state}", "-f", f"context={STATUS_CONTEXT}",
            "-f", f"description={description}", "-f", f"target_url={target_url}",
        ],
        check=True,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )


def flatten_run_pages(pages: Any) -> list[dict[str, Any]]:
    if not isinstance(pages, list):
        return []
    return [
        run
        for page in pages
        if isinstance(page, dict)
        for run in page.get("workflow_runs", [])
        if isinstance(run, dict)
    ]


def run_matches_pr(
    run: dict[str, Any],
    pr_number: int,
    head_sha: str,
    head_repo: str,
    head_branch: str,
    base_sha: str,
) -> bool:
    if (
        run.get("event") != "pull_request"
        or run.get("head_sha") != head_sha
        or run.get("head_branch") != head_branch
        or (run.get("head_repository") or {}).get("full_name") != head_repo
    ):
        return False
    pull_requests = run.get("pull_requests")
    if not isinstance(pull_requests, list) or len(pull_requests) != 1:
        return False
    record = pull_requests[0]
    if not isinstance(record, dict) or record.get("number") != pr_number:
        return False
    record_head = record.get("head") or {}
    record_base = record.get("base") or {}
    return bool(
        record_head.get("sha") == head_sha
        and record_head.get("ref") == head_branch
        and (record_head.get("repo") or {}).get("full_name") == head_repo
        and record_base.get("sha") == base_sha
        and record_base.get("ref") == "main"
    )


def latest_matching_run(
    runs: list[dict[str, Any]],
    pr_number: int,
    head_sha: str,
    head_repo: str,
    head_branch: str,
    base_sha: str,
) -> dict[str, Any] | None:
    matches = [
        run for run in runs
        if run_matches_pr(run, pr_number, head_sha, head_repo, head_branch, base_sha)
    ]
    if not matches:
        return None
    return max(
        matches,
        key=lambda item: (int(item.get("run_number") or 0), int(item.get("run_attempt") or 0)),
    )


def required_job_failures(jobs: list[dict[str, Any]], full_ci_required: bool) -> list[str]:
    failures: list[str] = []
    by_name: dict[str, list[dict[str, Any]]] = {}
    for job in jobs:
        by_name.setdefault(str(job.get("name") or ""), []).append(job)

    for name in ("detect-changes", "policy-checks", "required-ci"):
        matches = by_name.get(name, [])
        if len(matches) != 1:
            failures.append(f"required job {name!r} is missing or ambiguous")
        elif matches[0].get("conclusion") != "success":
            failures.append(f"required job {name!r} concluded {matches[0].get('conclusion')}")

    fast_jobs = [
        job for name, values in by_name.items()
        if name.startswith("Fast CI reusable workflow /")
        for job in values
    ]
    if not fast_jobs:
        failures.append("Fast CI reusable workflow produced no job records")
    for job in fast_jobs:
        if job.get("conclusion") not in ("success", "skipped"):
            failures.append(
                f"Fast CI job {job.get('name')!r} concluded {job.get('conclusion')}"
            )

    full_jobs = by_name.get("Full CI when requested", [])
    if len(full_jobs) != 1:
        failures.append("Full CI job is missing or ambiguous")
    elif full_ci_required and full_jobs[0].get("conclusion") != "success":
        failures.append(
            f"Full CI is required but concluded {full_jobs[0].get('conclusion')}"
        )
    elif not full_ci_required and full_jobs[0].get("conclusion") not in ("success", "skipped"):
        failures.append(
            f"optional Full CI concluded {full_jobs[0].get('conclusion')}"
        )
    return failures


def read_event() -> dict[str, Any]:
    return json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))


def resolve_live_pr(pr_number: int) -> dict[str, Any]:
    return gh_json(f"repos/{REPOSITORY}/pulls/{pr_number}")


def resolve_pr_number_from_run(run: dict[str, Any]) -> int | None:
    # The workflow_run PR record is the only authority for mapping a completed
    # run to a PR. Head-branch fallback is identification, not authorization.
    prs = run.get("pull_requests")
    if not isinstance(prs, list) or len(prs) != 1:
        return None
    record = prs[0]
    if not isinstance(record, dict) or not isinstance(record.get("number"), int):
        return None
    return record["number"]


def verified_live_pr(pr: dict[str, Any], head_sha: str, head_repo: str) -> tuple[bool, str]:
    if pr.get("state") != "open" or pr.get("merged"):
        return False, "PR is no longer open"
    if (pr.get("base") or {}).get("ref") != "main":
        return False, "PR no longer targets main"
    if (pr.get("head") or {}).get("sha") != head_sha:
        return False, "PR head changed"
    if ((pr.get("head") or {}).get("repo") or {}).get("full_name") != head_repo:
        return False, "PR source repository changed"
    if head_repo != REPOSITORY:
        return False, "fork PRs retain the existing no-status behavior"
    if not pr.get("merge_commit_sha"):
        return False, "live PR has no merge SHA"
    return True, "live PR identity verified"


def target_url(run_id: int | str, attempt: int | str | None = None) -> str:
    url = f"https://github.com/{REPOSITORY}/actions/runs/{run_id}"
    return url if attempt is None else f"{url}?attempt={attempt}"



def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def run_started_after_event(run: dict[str, Any], event_updated_at: str) -> bool:
    event_time = _parse_timestamp(event_updated_at)
    run_time = _parse_timestamp(run.get("created_at"))
    return event_time is not None and run_time is not None and run_time >= event_time


def latest_context_status(statuses: list[dict[str, Any]]) -> dict[str, Any] | None:
    matching = [item for item in statuses if item.get("context") == STATUS_CONTEXT]
    if not matching:
        return None
    return max(matching, key=lambda item: str(item.get("created_at") or ""))


def pending_attestation_matches(
    statuses: list[dict[str, Any]], base_sha: str, run_id: int | str, attempt: int | str
) -> bool:
    latest = latest_context_status(statuses)
    return bool(
        latest
        and latest.get("state") == "pending"
        and latest.get("description") == f"Trusted pending; base={base_sha}"
        and latest.get("target_url") == target_url(run_id, attempt)
    )


def final_status_already_published(
    statuses: list[dict[str, Any]], base_sha: str, run_id: int | str, attempt: int | str
) -> bool:
    latest = latest_context_status(statuses)
    return bool(
        latest
        and latest.get("state") in ("success", "failure")
        and str(latest.get("description") or "").startswith(
            f"Trusted final; base={base_sha};"
        )
        and latest.get("target_url") == target_url(run_id, attempt)
    )


def publish_pending(event: dict[str, Any]) -> int:
    event_pr = event.get("pull_request") or {}
    pr_number = int(event_pr.get("number") or 0)
    event_head_sha = (event_pr.get("head") or {}).get("sha")
    event_head_repo = ((event_pr.get("head") or {}).get("repo") or {}).get("full_name")
    event_head_branch = (event_pr.get("head") or {}).get("ref")
    event_base_sha = (event_pr.get("base") or {}).get("sha")
    event_updated_at = event_pr.get("updated_at")
    if not all((pr_number, event_head_sha, event_head_repo, event_head_branch, event_base_sha, event_updated_at)):
        print("Missing PR event identity/base timestamp; no status published.")
        return 0

    # Keep the original ~60s discovery window while limiting REST polling
    # to eight attempts (16 GETs at most instead of up to 60).
    for attempt in range(8):
        pr = resolve_live_pr(pr_number)
        valid, reason = verified_live_pr(pr, event_head_sha, event_head_repo)
        if not valid:
            print(f"Stale pull_request_target event ignored: {reason}")
            return 0
        live_base_sha = (pr.get("base") or {}).get("sha")
        if live_base_sha != event_base_sha:
            print("PR base changed after pull_request_target event; no status published.")
            return 0

        runs_pages = gh_json(
            "--paginate", "--slurp",
            f"repos/{REPOSITORY}/actions/workflows/pr-gate.yml/runs?event=pull_request&per_page=100",
        )
        latest = latest_matching_run(
            flatten_run_pages(runs_pages),
            pr_number,
            event_head_sha,
            event_head_repo,
            event_head_branch,
            event_base_sha,
        )
        if latest and run_started_after_event(latest, event_updated_at):
            statuses = gh_json(
                f"repos/{REPOSITORY}/commits/{pr['merge_commit_sha']}/statuses?per_page=100"
            )
            if final_status_already_published(statuses, live_base_sha, latest["id"], latest.get("run_attempt", 1)):
                print("Final trusted status already exists for this run/base; pending not rewritten.")
                return 0
            if latest.get("status") in ("queued", "in_progress", "waiting", "requested", "completed"):
                gh_status(
                    pr["merge_commit_sha"],
                    "pending",
                    f"Trusted pending; base={live_base_sha}",
                    target_url(latest["id"], latest.get("run_attempt", 1)),
                )
                print(
                    f"Published trusted pending for PR #{pr_number}, run {latest['id']}, "
                    f"base {live_base_sha}."
                )
                return 0
        if attempt < 7:
            time.sleep(min(2 * (attempt + 1), 15))

    # Do not create an unattached pending status. The final publisher will fail
    # closed unless it can match a trusted pending attestation to this exact
    # merge SHA, base SHA and completed PR Gate run.
    print(f"No PR Gate run newer than the PR event was found for PR #{pr_number}; no status published.")
    return 0


def publish_final(event: dict[str, Any]) -> int:
    event_run = event.get("workflow_run") or {}
    if event_run.get("name") != "PR Gate" or event_run.get("event") != "pull_request":
        print("Not a completed PR Gate pull_request run; ignored.")
        return 0

    run_id = int(event_run.get("id") or 0)
    event_attempt = int(event_run.get("run_attempt") or 0)
    if not run_id or not event_attempt:
        print("Missing workflow run ID/attempt; no status published.")
        return 0
    run = gh_json(f"repos/{REPOSITORY}/actions/runs/{run_id}")
    if (
        run.get("id") != run_id
        or int(run.get("run_attempt") or 0) != event_attempt
        or run.get("event") != "pull_request"
        or run.get("path") != WORKFLOW_PATH
        or run.get("status") != "completed"
    ):
        print("Workflow run metadata did not match the trusted PR Gate contract; ignored.")
        return 0

    pr_number = resolve_pr_number_from_run(run)
    if not pr_number:
        print("No unique live PR matches the completed run; no status published.")
        return 0

    head_sha = run.get("head_sha")
    head_repo = (run.get("head_repository") or {}).get("full_name")
    head_branch = run.get("head_branch")
    if not head_sha or not head_repo or not head_branch:
        print("Completed run lacks source identity; no status published.")
        return 0

    pr = resolve_live_pr(pr_number)
    valid, reason = verified_live_pr(pr, head_sha, head_repo)
    if not valid:
        print(f"Completed run is stale or no longer mergeable: {reason}")
        return 0

    merge_sha = pr["merge_commit_sha"]
    base_sha = (pr.get("base") or {}).get("sha")
    if not base_sha:
        print("Live PR base SHA is unavailable; no status published.")
        return 0
    run_prs = run.get("pull_requests")
    if not isinstance(run_prs, list) or len(run_prs) != 1:
        print("Completed run must contain exactly one PR identity record; no status published.")
        return 0
    record = run_prs[0]
    record_head = record.get("head") or {} if isinstance(record, dict) else {}
    record_base = record.get("base") or {} if isinstance(record, dict) else {}
    if (
        not isinstance(record, dict)
        or record.get("number") != pr_number
        or record_head.get("sha") != head_sha
        or record_head.get("ref") != head_branch
        or (record_head.get("repo") or {}).get("full_name") != head_repo
        or record_base.get("sha") != base_sha
        or record_base.get("ref") != (pr.get("base") or {}).get("ref")
    ):
        print("Completed run lacks an exact matching PR head/base/source record; no status published.")
        return 0

    # A pending status written by pull_request_target binds this run ID and
    # base SHA to the current merge SHA. It prevents a completed run from an
    # earlier base revision being replayed against a newer merge commit.
    attested = False
    # Pending attestation should be published shortly after PR Gate starts.
    # Use bounded backoff: eight checks over ~90s instead of up to 90 checks.
    for attempt in range(8):
        statuses = gh_json(
            f"repos/{REPOSITORY}/commits/{merge_sha}/statuses?per_page=100"
        )
        if pending_attestation_matches(statuses, base_sha, run_id, event_attempt):
            attested = True
            break
        if attempt < 7:
            time.sleep(min(2 ** (attempt + 1), 20))
    if not attested:
        print("No matching trusted pending attestation for current merge/base/run; stale result ignored.")
        return 0

    # Recheck the live PR and newest run after the wait; never publish a result
    # if the head, base, merge SHA, or run attempt changed while waiting.
    pr = resolve_live_pr(pr_number)
    valid, reason = verified_live_pr(pr, head_sha, head_repo)
    if not valid:
        print(f"PR changed while awaiting pending attestation: {reason}")
        return 0
    if pr.get("merge_commit_sha") != merge_sha or (pr.get("base") or {}).get("sha") != base_sha:
        print("PR merge/base SHA changed while awaiting pending attestation; stale result ignored.")
        return 0

    pages = gh_json(
        "--paginate", "--slurp",
        f"repos/{REPOSITORY}/actions/workflows/pr-gate.yml/runs?event=pull_request&per_page=100",
    )
    runs = flatten_run_pages(pages)
    runs.append(run)
    latest = latest_matching_run(runs, pr_number, head_sha, head_repo, head_branch, base_sha)
    if (
        not latest
        or latest.get("id") != run_id
        or int(latest.get("run_attempt") or 0) != event_attempt
    ):
        print("A newer PR Gate run or rerun exists; stale result ignored.")
        return 0

    statuses = gh_json(
        f"repos/{REPOSITORY}/commits/{merge_sha}/statuses?per_page=100"
    )
    if not pending_attestation_matches(statuses, base_sha, run_id, event_attempt):
        print("Trusted pending attestation was superseded; no final status published.")
        return 0

    jobs_pages = gh_json(
        "--paginate", "--slurp",
        f"repos/{REPOSITORY}/actions/runs/{run_id}/jobs?per_page=100",
    )
    jobs = [
        job
        for page in jobs_pages
        if isinstance(page, dict)
        for job in page.get("jobs", [])
        if isinstance(job, dict)
    ]
    labels = {item.get("name") for item in pr.get("labels", []) if isinstance(item, dict)}
    failures = required_job_failures(jobs, "full-ci" in labels)
    if run.get("conclusion") != "success":
        failures.append(f"PR Gate workflow concluded {run.get('conclusion')}")

    state = "success" if not failures else "failure"
    description = (
        f"Trusted final; base={base_sha}; required jobs passed"
        if not failures
        else f"Trusted final; base={base_sha}; " + "; ".join(failures)
    )
    gh_status(merge_sha, state, description[:140], target_url(run_id, event_attempt))
    print(f"Published trusted {state} for PR #{pr_number}, merge SHA {merge_sha}.")
    if failures:
        print("\n".join(failures), file=sys.stderr)
    return 0


def main() -> int:
    event = read_event()
    event_name = os.environ.get("GITHUB_EVENT_NAME")
    if event_name == "pull_request_target":
        return publish_pending(event)
    if event_name == "workflow_run":
        return publish_final(event)
    print(f"Unsupported event: {event_name}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
