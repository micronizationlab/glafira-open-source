#!/usr/bin/env python3
"""Read-only, fail-closed policy audit. Must run from a trusted base revision."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.bots.common.policy import classify_risk, load_policy

API = "https://api.github.com"
APPROVAL_MAX_AGE = timedelta(days=7)
ACTIVE_CHECK_ID = None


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


def create_pending_check(repository, token, head_sha):
    payload = {"name": "trusted-pr-policy-audit", "head_sha": head_sha, "status": "in_progress"}
    request = Request(
        f"{API}/repos/{repository}/check-runs",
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
    if result.get("head_sha") != head_sha or not result.get("id"):
        raise RuntimeError("Could not create trusted audit check on the verified PR head SHA")
    return result["id"]


def complete_check(repository, token, check_id, head_sha, conclusion, summary):
    request = Request(
        f"{API}/repos/{repository}/check-runs/{check_id}",
        data=json.dumps({
            "status": "completed",
            "conclusion": conclusion,
            "output": {"title": "Trusted PR policy audit: " + conclusion.upper(), "summary": summary},
        }).encode("utf-8"),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
        method="PATCH",
    )
    with urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))
    if result.get("head_sha") != head_sha:
        raise RuntimeError("Trusted audit check completion did not match the verified head SHA")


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
    risk = classify_risk(policy, files)
    reasons = []
    review = policy["review"]
    approved = {item.casefold() for item in approvals}
    if risk == "forbidden":
        reasons.append("A forbidden path is included in this PR.")
    if risk == "high" and review.get("require_human_for_high_risk", True) and not approvals:
        reasons.append("High-risk changes require a human approval on the exact current head SHA.")
    from scripts.bots.common.policy import any_match
    category_rules = {
        "require_human_for_contract_changes": ("contracts/**",),
        "require_human_for_tokenomics_changes": ("docs/economy/**", "**/*token*", "**/*ledger*"),
        "require_human_for_vpn_entitlement_changes": ("src/core/vpn/**", "**/*entitlement*"),
        "require_human_for_security_changes": ("src/security/**", "scripts/bots/**", ".github/ai-policy.json", ".github/workflows/trusted-pr-policy-audit.yml"),
    }
    required_approvers = review.get("required_approvers", {})
    for setting, patterns in category_rules.items():
        if review.get(setting, False) and any_match(files, patterns):
            required = {name.casefold() for name in required_approvers.get(setting, [])}
            if not required:
                reasons.append(f"{setting} is enabled but has no configured required approver.")
            elif not (approved & required):
                reasons.append(f"Changes covered by {setting} require a configured owner/specialist approval.")
    return {
        "risk": risk,
        "approved_by": sorted(approved),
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


def has_owner_approval(comments, repository_owner, head_sha, now=None):
    """Accept an explicit owner attestation bound to this exact PR head SHA."""
    owner = repository_owner.casefold()
    approve = f"/owner-approve {head_sha}"
    revoke = f"/owner-revoke {head_sha}"
    decision = False
    ordered = sorted(
        comments,
        key=lambda item: (item.get("updated_at") or item.get("created_at") or "", item.get("id", 0)),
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
        if not _recent(comment.get("updated_at") or comment.get("created_at"), now):
            continue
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
    global ACTIVE_CHECK_ID
    ACTIVE_CHECK_ID = create_pending_check(repository, token, expected_head)

    # Always use a fresh API snapshot, never stale event payload fields.
    pull = fetch_pull_request(repository, pr_number, token)
    pr_author = pull["user"]["login"]
    if not isinstance(pr_author, str) or not pr_author.strip():
        raise ValueError("PR author login is missing; cannot verify reviewer independence")
    base_sha = pull["base"]["sha"]
    head_sha = pull["head"]["sha"]
    base_ref = pull["base"]["ref"]
    if base_ref != "main":
        raise RuntimeError(f"Trusted policy audit only supports PRs targeting main, not {base_ref!r}")
    if base_sha != expected_base or head_sha != expected_head:
        raise RuntimeError("PR base/head changed after trusted resolution; refusing mixed-revision audit")
    if any(len(value) != 40 or any(ch not in "0123456789abcdef" for ch in value) for value in (base_sha, head_sha)):
        raise ValueError("Malformed PR base/head SHA")
    if any(len(value) != 40 or any(ch not in "0123456789abcdef" for ch in value) for value in (base_sha, head_sha)):
        raise ValueError("Malformed PR base/head SHA")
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
        # Owner attestation is an explicit owner decision; normalize casing so
        # the report and specialist-gate comparison remain deterministic.
        approvals = sorted(set(approvals + [repository_owner.casefold()]))
    result = evaluate(policy, files, approvals)

    budgets = policy["budgets"]
    over_budget = budget_exceeded(policy, files, patch_lines)
    if over_budget:
        result["blocked"] = True
        result["reasons"].append("Configured changed-file or patch-line budget exceeded.")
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
        "budget_warning": over_budget,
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
    conclusion = "failure" if result["blocked"] else "success"
    complete_check(
        repository, token, ACTIVE_CHECK_ID, head_sha, conclusion,
        "\\n".join(result["reasons"]) if result["reasons"] else "Policy checks passed for the verified base/head revision.",
    )
    ACTIVE_CHECK_ID = None
    return 1 if result["blocked"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"PR policy audit failed closed: {exc}", file=sys.stderr)
        if ACTIVE_CHECK_ID:
            try:
                repository = os.environ.get("GITHUB_REPOSITORY", "")
                token = os.environ.get("GITHUB_TOKEN", "")
                head_sha = os.environ.get("EXPECTED_HEAD_SHA", "")
                complete_check(repository, token, ACTIVE_CHECK_ID, head_sha, "failure", f"Audit failed closed: {exc}")
            except Exception as check_exc:
                print(f"Could not finalize trusted audit check: {check_exc}", file=sys.stderr)
        sys.exit(1)
