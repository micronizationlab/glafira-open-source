#!/usr/bin/env python3
"""Read-only, fail-closed policy audit. Must run from a trusted base revision."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.bots.common.policy import classify_risk, load_policy

API = "https://api.github.com"


def _git(*args):
    executable = shutil.which("git")
    if not executable:
        raise RuntimeError("git executable is unavailable")
    return subprocess.run(
        [executable, *args],
        check=True,
        capture_output=True,
        text=False,
        timeout=30,
    ).stdout


def changed_paths_and_patch_lines(base_sha, head_sha):
    # Disabling rename detection yields a deletion and an addition, so both the
    # protected source path and destination path are classified independently.
    comparison = f"{base_sha}...{head_sha}"
    names_raw = _git("diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", comparison, "--")
    paths = [os.fsdecode(item) for item in names_raw.split(b"\0") if item]
    numstat_raw = _git("diff", "--no-ext-diff", "--no-renames", "--numstat", "-z", comparison, "--")
    patch_lines = 0
    for record in numstat_raw.split(b"\0"):
        if not record:
            continue
        fields = record.split(b"\t", 2)
        if len(fields) < 3:
            raise ValueError("Unexpected NUL-delimited git numstat record")
        added, deleted = fields[0], fields[1]
        if added.isdigit() and deleted.isdigit():
            patch_lines += int(added) + int(deleted)
    return sorted(set(paths)), patch_lines


def has_human_approval(reviews, pr_author, allowed_associations, forbidden_actors, head_sha):
    allowed = set(allowed_associations)
    forbidden = {actor.casefold() for actor in forbidden_actors}
    latest_by_reviewer = {}
    ordered = sorted(
        reviews,
        key=lambda item: (item.get("submitted_at") or "", item.get("id", 0)),
    )
    for review in ordered:
        state = (review.get("state") or "").upper()
        # A COMMENTED review is not an approval decision and must not erase one.
        if state == "COMMENTED":
            continue
        user = review.get("user") or {}
        login = (user.get("login") or "").casefold()
        if login:
            latest_by_reviewer[login] = review
    approvals = []
    for reviewer, review in latest_by_reviewer.items():
        user = review.get("user") or {}
        if (
            review.get("state") == "APPROVED"
            and user.get("type") == "User"
            and reviewer not in forbidden
            and not reviewer.endswith("[bot]")
            and reviewer != (pr_author or "").casefold()
            and review.get("author_association") in allowed
            and review.get("commit_id") == head_sha
        ):
            approvals.append(reviewer)
    return sorted(set(approvals))


def evaluate(policy, files, approvals):
    risk = classify_risk(policy, files)
    reasons = []
    if risk == "forbidden":
        reasons.append("A forbidden path is included in this PR.")
    if risk == "high" and policy["review"].get("require_human_for_high_risk", True) and not approvals:
        reasons.append("High-risk changes require a human APPROVED review on the exact current head SHA.")
    return {
        "risk": risk,
        "approved_by": approvals,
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
        query = urlencode({"per_page": 100, "page": page})
        request = Request(
            f"{API}/repos/{repository}/pulls/{pr_number}/reviews?{query}",
            headers=headers,
        )
        with urlopen(request, timeout=20) as response:
            batch = json.loads(response.read().decode("utf-8"))
        if not isinstance(batch, list):
            raise ValueError("GitHub reviews response must be a list")
        reviews.extend(batch)
        if len(batch) < 100:
            return reviews
        page += 1


def fetch_pull_request(repository, pr_number, token):
    request = Request(
        f"{API}/repos/{repository}/pulls/{pr_number}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urlopen(request, timeout=20) as response:
        pull = json.loads(response.read().decode("utf-8"))
    if not isinstance(pull, dict) or not pull.get("base") or not pull.get("head"):
        raise ValueError("GitHub pull request response is incomplete")
    return pull


def fetch_all_issue_comments(repository, pr_number, token):
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    comments = []
    page = 1
    while True:
        query = urlencode({"per_page": 100, "page": page})
        request = Request(
            f"{API}/repos/{repository}/issues/{pr_number}/comments?{query}",
            headers=headers,
        )
        with urlopen(request, timeout=20) as response:
            batch = json.loads(response.read().decode("utf-8"))
        if not isinstance(batch, list):
            raise ValueError("GitHub issue comments response must be a list")
        comments.extend(batch)
        if len(batch) < 100:
            return comments
        page += 1


def has_owner_approval(comments, repository_owner, head_sha):
    """Accept an explicit owner attestation bound to this exact PR head SHA."""
    owner = repository_owner.casefold()
    approve = f"/owner-approve {head_sha}"
    revoke = f"/owner-revoke {head_sha}"
    decision = False
    ordered = sorted(
        comments,
        key=lambda item: (item.get("created_at") or "", item.get("id", 0)),
    )
    for comment in ordered:
        user = comment.get("user") or {}
        login = (user.get("login") or "").casefold()
        if (
            user.get("type") != "User"
            or login != owner
            or comment.get("author_association") != "OWNER"
        ):
            continue
        body = (comment.get("body") or "").strip()
        if body == approve:
            decision = True
        elif body == revoke:
            decision = False
    return decision


def _safe_markdown_path(path):
    # Hex encoding makes attacker-controlled names inert in Markdown summaries.
    return path.encode("utf-8", "surrogateescape").hex()


def main():
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    event_path = os.environ.get("GITHUB_EVENT_PATH", "")
    policy_file = os.environ.get("POLICY_FILE", ".github/ai-policy.json")
    if not repository or not token or not event_path:
        raise RuntimeError("Missing GITHUB_REPOSITORY, GITHUB_TOKEN or GITHUB_EVENT_PATH")

    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    pull = event.get("pull_request")
    if pull:
        pr_number = int(pull["number"])
        pr_author = pull["user"]["login"]
        base_sha = pull["base"]["sha"]
        head_sha = pull["head"]["sha"]
        base_ref = pull["base"]["ref"]
    elif event.get("issue", {}).get("pull_request"):
        pr_number = int(event["issue"]["number"])
        pull = fetch_pull_request(repository, pr_number, token)
        pr_author = pull["user"]["login"]
        base_sha = pull["base"]["sha"]
        head_sha = pull["head"]["sha"]
        base_ref = pull["base"]["ref"]
    else:
        raise RuntimeError("This audit only supports pull request events and pull request comments")
    if base_ref != "main":
        raise RuntimeError(f"Trusted policy audit only supports PRs targeting main, not {base_ref!r}")

    policy = load_policy(policy_file)
    if policy["review"].get("owner_approved_prs"):
        raise ValueError("PR-number owner exceptions are prohibited; authorize the exact head through a human review")

    files, patch_lines = changed_paths_and_patch_lines(base_sha, head_sha)
    reviews = fetch_all_reviews(repository, pr_number, token)
    approvals = has_human_approval(
        reviews,
        pr_author,
        policy.get("allowed_actor_associations", ["OWNER", "MEMBER", "COLLABORATOR"]),
        policy.get("forbidden_actors", []),
        head_sha,
    )
    owner_comments = fetch_all_issue_comments(repository, pr_number, token)
    repository_owner = repository.split("/", 1)[0]
    if has_owner_approval(owner_comments, repository_owner, head_sha):
        approvals = sorted(set(approvals + [repository_owner]))
    result = evaluate(policy, files, approvals)

    budgets = policy["budgets"]
    report = {
        "scenario": "pr-policy-audit",
        "repository": repository,
        "pull_request": pr_number,
        "base_sha": base_sha,
        "head_sha": head_sha,
        "risk": result["risk"],
        "changed_files": files,
        "changed_file_count": len(files),
        "patch_lines": patch_lines,
        "budget_warning": (
            len(files) > int(budgets["max_files_changed"])
            or patch_lines > int(budgets["max_patch_lines"])
        ),
        "human_approvals": result["approved_by"],
        "status": "blocked" if result["blocked"] else "passed",
        "reasons": result["reasons"],
    }
    Path("ai-policy-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        lines = [
            "## GLAFIRA PR Policy Audit", "",
            f"- PR: #{pr_number}",
            f"- Base SHA: {base_sha}",
            f"- Head SHA: {head_sha}",
            f"- Risk: {result['risk']}",
            f"- Changed files: {len(files)}",
            f"- Patch lines: {patch_lines}",
            f"- Human approvals on current head: {', '.join(result['approved_by']) or 'none'}",
            f"- Result: {report['status'].upper()}",
        ]
        if report["budget_warning"]:
            lines += ["", "Budget visibility warning: PR exceeds the configured file or patch-line threshold."]
        if files:
            lines += ["", "### Changed paths"] + [f"- path-utf8-hex: {_safe_markdown_path(path)}" for path in files]
        if result["reasons"]:
            lines += ["", "### Blocking reasons"] + [f"- {reason}" for reason in result["reasons"]]
        with open(summary_path, "a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")

    print(json.dumps(report, ensure_ascii=True))
    return 1 if result["blocked"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"PR policy audit failed closed: {exc}", file=sys.stderr)
        sys.exit(1)
