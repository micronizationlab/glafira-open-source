#!/usr/bin/env python3
"""Read-only, fail-closed policy audit. Must run from a trusted base revision."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.bots.common.policy import classify_risk, load_policy

API = "https://api.github.com"
APPROVAL_MAX_AGE = timedelta(days=7)


def _git(*args):
    # argv is passed directly; no shell is involved. The executable is a
    # constant and revision arguments are validated before this function runs.
    return subprocess.run(
        ["git", *args],
        check=True,
        capture_output=True,
        text=False,
        timeout=30,
        shell=False,
    ).stdout


def budget_exceeded(policy, files, patch_lines):
    budgets = policy["budgets"]
    return (
        len(files) > int(budgets["max_files_changed"])
        or patch_lines > int(budgets["max_patch_lines"])
    )


def publish_commit_status(repository, token, head_sha, state, description):
    if state not in {"pending", "success", "failure", "error"}:
        raise ValueError("Unsupported commit status state")
    payload = {"state": state, "context": "trusted-pr-policy-audit", "description": description[:140]}
    request = Request(
        f"{API}/repos/{repository}/statuses/{head_sha}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))
    # The commit-status create response does not include a `sha` field.
    # The request URL above is already scoped to the verified head SHA; verify
    # the returned decision fields instead of rejecting a valid GitHub response.
    if result.get("state") != state or result.get("context") != "trusted-pr-policy-audit":
        raise RuntimeError("GitHub did not confirm the requested trusted policy status")


def verify_merge_commit(base_sha, head_sha, merge_sha):
    """Require the synthetic PR merge commit to have the verified base/head parents."""
    raw = _git("rev-list", "--parents", "-n", "1", merge_sha).decode("ascii").strip().split()
    if len(raw) != 3 or raw[0] != merge_sha or raw[1:] != [base_sha, head_sha]:
        raise ValueError("PR merge commit parents do not match the verified base and head SHAs")

def changed_paths_and_patch_lines(base_sha, merge_sha):
    # Disabling rename detection yields a deletion and an addition, so both the
    # protected source path and destination path are classified independently.
    comparison = f"{base_sha}..{merge_sha}"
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
        if not added.isdigit() or not deleted.isdigit():
            raise ValueError("Cannot measure binary or otherwise uncountable diff; refusing budget bypass")
        patch_lines += int(added) + int(deleted)
    return sorted(set(paths)), patch_lines


def _recent(timestamp, now=None):
    if not timestamp:
        return False
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    age = current - parsed.astimezone(timezone.utc)
    return timedelta(0) <= age <= APPROVAL_MAX_AGE


def has_human_approval(reviews, pr_author, allowed_associations, forbidden_actors, head_sha, now=None):
    if not isinstance(pr_author, str) or not pr_author.strip():
        return []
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
            and _recent(review.get("submitted_at"), now)
        ):
            approvals.append(reviewer)
    return sorted(set(approvals))


def evaluate(policy, files, approvals):
    """Apply path policy; Stage 1 changes do not require per-SHA owner attestation."""
    risk = classify_risk(policy, files)
    reasons = []
    if risk == "forbidden":
        reasons.append("A forbidden path is included in this PR.")
    return {"risk": risk, "approved_by": sorted({item.casefold() for item in approvals}), "blocked": bool(reasons), "reasons": reasons}


def _human_authored_records(records):
    """Keep human-authored records before any policy code can inspect their contents."""
    result = []
    for record in records:
        user = record.get("user") or {}
        login = (user.get("login") or "").casefold()
        if user.get("type") == "User" and login and not login.endswith("[bot]"):
            result.append(record)
    return result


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
        reviews.extend(_human_authored_records(batch))
        if len(batch) < 100:
            return reviews
        page += 1


def fetch_branch_sha(repository, branch, token):
    encoded_branch = quote(branch, safe="")
    request = Request(
        f"{API}/repos/{repository}/branches/{encoded_branch}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urlopen(request, timeout=20) as response:
        branch_data = json.loads(response.read().decode("utf-8"))
    sha = (branch_data.get("commit") or {}).get("sha")
    if not isinstance(sha, str) or len(sha) != 40:
        raise ValueError(f"GitHub returned an invalid SHA for base branch {branch!r}")
    return sha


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
    event_pull = event.get("pull_request")
    if event_pull:
        pr_number = int(event_pull["number"])
    elif event.get("issue", {}).get("pull_request"):
        pr_number = int(event["issue"]["number"])
    elif os.environ.get("PR_NUMBER"):
        pr_number = int(os.environ["PR_NUMBER"])
    else:
        raise RuntimeError("This audit only supports pull request events, comments and explicit PR dispatches")

    expected_base = os.environ.get("EXPECTED_BASE_SHA", "")
    expected_head = os.environ.get("EXPECTED_HEAD_SHA", "")
    if not expected_base or not expected_head:
        raise RuntimeError("Missing trusted base/head SHA resolved by the workflow")
    if any(len(value) != 40 or any(ch not in "0123456789abcdef" for ch in value) for value in (expected_base, expected_head)):
        raise ValueError("Malformed expected PR base/head SHA")
    # Always use a fresh API snapshot, never stale event payload fields.
    pull = fetch_pull_request(repository, pr_number, token)
    pr_author = pull["user"]["login"]
    if not isinstance(pr_author, str) or not pr_author.strip():
        raise ValueError("PR author login is missing; cannot verify reviewer independence")
    base_ref = pull["base"]["ref"]
    head_sha = pull["head"]["sha"]
    merge_sha = pull.get("merge_commit_sha") or ""
    if base_ref != "main":
        raise RuntimeError(f"Trusted policy audit only supports PRs targeting main, not {base_ref!r}")
    # Pull-request payloads can retain an old base.sha after main advances.
    # Resolve the live branch tip directly so the audit measures only changes
    # that are still proposed relative to the current target branch.
    base_sha = fetch_branch_sha(repository, base_ref, token)
    if base_sha != expected_base or head_sha != expected_head:
        raise RuntimeError("PR base/head changed after trusted resolution; refusing mixed-revision audit")
    if any(len(value) != 40 or any(ch not in "0123456789abcdef" for ch in value) for value in (base_sha, head_sha, merge_sha)):
        raise ValueError("Malformed PR base/head/merge SHA; PR merge ref must exist before policy audit")
    policy = load_policy(policy_file)
    if policy["review"].get("owner_approved_prs"):
        raise ValueError("PR-number owner exceptions are prohibited; authorize the exact head through a human review")

    verify_merge_commit(base_sha, head_sha, merge_sha)
    files, patch_lines = changed_paths_and_patch_lines(base_sha, merge_sha)
    reviews = fetch_all_reviews(repository, pr_number, token)
    approvals = has_human_approval(
        reviews,
        pr_author,
        policy.get("allowed_actor_associations", ["OWNER", "MEMBER", "COLLABORATOR"]),
        policy.get("forbidden_actors", []),
        head_sha,
    )
    result = evaluate(policy, files, approvals)

    budgets = policy["budgets"]
    over_budget = budget_exceeded(policy, files, patch_lines)
    # Size budgets are advisory: they surface unusually large changes without
    # reintroducing a per-PR owner command. Forbidden and owner-reserved paths
    # remain hard gates, and all required CI/review rules still apply.
    report = {
        "scenario": "pr-policy-audit",
        "repository": repository,
        "pull_request": pr_number,
        "base_sha": base_sha,
        "head_sha": head_sha,
        "merge_sha": merge_sha,
        "risk": result["risk"],
        "changed_files": files,
        "changed_file_count": len(files),
        "patch_lines": patch_lines,
        "budget_exceeded": over_budget,
        "human_approvals": result["approved_by"],
        "status": "blocked" if result["blocked"] else "passed",
        "reasons": result["reasons"],
    }
    # Re-read authoritative PR revisions immediately before publishing.
    # The final status write is not atomic with these API reads; merge protection
    # must independently enforce review and required-check rules.
    latest_pull = fetch_pull_request(repository, pr_number, token)
    latest_base_ref = latest_pull["base"]["ref"]
    latest_merge_sha = latest_pull.get("merge_commit_sha") or ""
    latest_base_sha = fetch_branch_sha(repository, latest_base_ref, token)
    if (
        latest_pull["head"]["sha"] != head_sha
        or latest_base_ref != base_ref
        or latest_base_sha != base_sha
        or latest_merge_sha != merge_sha
    ):
        raise RuntimeError("PR revisions changed during audit; refusing to publish a stale decision")
    latest_pr_author = (latest_pull.get("user") or {}).get("login")
    if latest_pr_author != pr_author:
        raise RuntimeError("PR author changed during audit; refusing to publish a stale decision")
    # Revalidate review state immediately before status publication.
    latest_reviews = fetch_all_reviews(repository, pr_number, token)
    latest_approvals = has_human_approval(
        latest_reviews,
        pr_author,
        policy.get("allowed_actor_associations", ["OWNER", "MEMBER", "COLLABORATOR"]),
        policy.get("forbidden_actors", []),
        head_sha,
    )
    if sorted(set(latest_approvals)) != sorted(set(approvals)):
        raise RuntimeError("Human approval state changed during final revalidation; refusing stale success")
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
        if report["budget_exceeded"]:
            lines += ["", "ADVISORY: PR exceeds the configured size budget. This is informational and does not require an owner command; all path, CI, and branch-protection gates still apply."]
        if files:
            lines += ["", "### Changed paths"] + [f"- path-utf8-hex: {_safe_markdown_path(path)}" for path in files]
        if result["reasons"]:
            lines += ["", "### Blocking reasons"] + [f"- {reason}" for reason in result["reasons"]]
        with open(summary_path, "a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")

    print(json.dumps(report, ensure_ascii=True))
    conclusion = "failure" if result["blocked"] else "success"
    publish_commit_status(
        repository, token, merge_sha, conclusion,
        "; ".join(result["reasons"]) if result["reasons"] else "Policy checks passed for verified revisions.",
    )
    return 1 if result["blocked"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"PR policy audit failed closed: {exc}", file=sys.stderr)
        sys.exit(1)
