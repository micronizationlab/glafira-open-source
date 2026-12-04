#!/usr/bin/env python3
"""Read-only, fail-closed policy audit for one GitHub pull request."""
import json
import os
import subprocess
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.bots.common.policy import classify_risk, load_policy

API = "https://api.github.com"


def changed_paths_and_patch_lines(base_sha, head_sha):
    comparison = f"{base_sha}...{head_sha}"
    names = subprocess.run(
        ["git", "diff", "--name-only", comparison],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    numstat = subprocess.run(
        ["git", "diff", "--numstat", comparison],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    patch_lines = 0
    for line in numstat:
        parts = line.split("\t", 2)
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            patch_lines += int(parts[0]) + int(parts[1])
    return sorted(set(names)), patch_lines


def has_human_approval(reviews, pr_author, allowed_associations):
    allowed = set(allowed_associations)
    latest_by_reviewer = {}
    for review in sorted(reviews, key=lambda item: (item.get("submitted_at") or "", item.get("id", 0))):
        user = (review.get("user") or {}).get("login")
        if user:
            latest_by_reviewer[user.lower()] = review
    approvals = []
    for reviewer, review in latest_by_reviewer.items():
        if (
            review.get("state") == "APPROVED"
            and reviewer != (pr_author or "").lower()
            and review.get("author_association") in allowed
        ):
            approvals.append(reviewer)
    return sorted(set(approvals))


def evaluate(policy, pr_number, files, approvals):
    risk = classify_risk(policy, files)
    review_policy = policy.get("review", {})
    explicit_owner_exception = int(pr_number) in [
        int(value) for value in review_policy.get("owner_approved_prs", [])
    ]
    reasons = []
    if risk == "forbidden":
        reasons.append("A forbidden path is included in this PR.")
    if (
        risk == "high"
        and review_policy.get("require_human_for_high_risk", True)
        and not approvals
        and not explicit_owner_exception
    ):
        reasons.append("High-risk changes require an APPROVED review by a human other than the PR author.")
    return {
        "risk": risk,
        "approved_by": approvals,
        "explicit_owner_exception": explicit_owner_exception,
        "blocked": bool(reasons),
        "reasons": reasons,
    }


def fetch_all_reviews(repository, pr_number, token):
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    reviews = []
    page = 1
    while True:
        response = requests.get(
            f"{API}/repos/{repository}/pulls/{pr_number}/reviews",
            headers=headers, params={"per_page": 100, "page": page}, timeout=20,
        )
        response.raise_for_status()
        batch = response.json()
        reviews.extend(batch)
        if len(batch) < 100:
            return reviews
        page += 1


def main():
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    if not repository or not token or not event_path:
        raise RuntimeError("Missing GITHUB_REPOSITORY, GITHUB_TOKEN or GITHUB_EVENT_PATH")

    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    pull = event.get("pull_request")
    if not pull:
        raise RuntimeError("This audit only supports pull_request events")

    pr_number = int(pull["number"])
    pr_author = pull["user"]["login"]
    base_sha = pull["base"]["sha"]
    head_sha = pull["head"]["sha"]
    policy = load_policy(os.environ.get("POLICY_FILE", ".github/ai-policy.yaml"))
    files, patch_lines = changed_paths_and_patch_lines(base_sha, head_sha)
    reviews = fetch_all_reviews(repository, pr_number, token)
    approvals = has_human_approval(
        reviews, pr_author,
        policy.get("allowed_actor_associations", ["OWNER", "MEMBER", "COLLABORATOR"]),
    )
    result = evaluate(policy, pr_number, files, approvals)

    budgets = policy.get("budgets", {})
    report = {
        "scenario": "pr-policy-audit",
        "repository": repository,
        "pull_request": pr_number,
        "head_sha": head_sha,
        "risk": result["risk"],
        "changed_files": files,
        "changed_file_count": len(files),
        "patch_lines": patch_lines,
        "budget_warning": (
            len(files) > int(budgets.get("max_files_changed", 20))
            or patch_lines > int(budgets.get("max_patch_lines", 800))
        ),
        "human_approvals": result["approved_by"],
        "explicit_owner_exception": result["explicit_owner_exception"],
        "status": "blocked" if result["blocked"] else "passed",
        "reasons": result["reasons"],
    }
    Path("ai-policy-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        lines = [
            "## GLAFIRA PR Policy Audit", "",
            f"- PR: #{pr_number}",
            f"- Head SHA: {head_sha}",
            f"- Risk: {result['risk']}",
            f"- Changed files: {len(files)}",
            f"- Patch lines: {patch_lines}",
            f"- Human approvals: {', '.join(result['approved_by']) or 'none'}",
            f"- Explicit owner exception: {result['explicit_owner_exception']}",
            f"- Result: {report['status'].upper()}",
        ]
        if report["budget_warning"]:
            lines += ["", "Budget visibility warning: PR exceeds the configured 20-file or 800-line threshold."]
        if files:
            lines += ["", "### Changed paths"] + [f"- {path}" for path in files]
        if result["reasons"]:
            lines += ["", "### Blocking reasons"] + [f"- {reason}" for reason in result["reasons"]]
        with open(summary_path, "a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")

    print(json.dumps(report, ensure_ascii=False))
    return 1 if result["blocked"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"PR policy audit failed closed: {exc}", file=sys.stderr)
        sys.exit(1)