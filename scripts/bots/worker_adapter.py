import datetime
import os
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from common.github_api import add_labels, get_issue
from common.policy import load_policy, validate_changed_files
from common.report import ensure_dir, set_env, write_json, write_text


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=os.environ.get("GITHUB_WORKSPACE", "."),
        capture_output=True, text=True, check=False
    )


def changed_files():
    result = git("status", "--porcelain", "--untracked-files=all")
    paths = []
    for line in result.stdout.splitlines():
        if len(line) >= 4:
            path = line[3:].strip()
            if " -> " in path:
                path = path.split(" -> ", 1)[1].strip('"')
            paths.append(path)
    return sorted(set(paths))


def patch_line_count(files):
    result = git("diff", "--numstat", "HEAD")
    total = 0
    tracked = set()
    for line in result.stdout.splitlines():
        parts = line.split("\t", 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            total += int(parts[0]) + int(parts[1])
            tracked.add(parts[2])
    for path in files:
        if path not in tracked and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as stream:
                    total += sum(1 for _ in stream)
            except (OSError, UnicodeError):
                total += 1
    return total


def run_command(command, timeout):
    # Worker code receives no GitHub credential. Only the trusted workflow
    # wrapper can create a PR after policy validation.
    env = {k: v for k, v in os.environ.items()
           if k not in {"GITHUB_TOKEN", "BOT_PAT", "GH_TOKEN"}}
    return subprocess.run(
        shlex.split(command), cwd=os.environ.get("GITHUB_WORKSPACE", "."),
        env=env, timeout=timeout, capture_output=True, text=True, check=False
    )


def main():
    repo = os.environ.get("REPOSITORY", "")
    number = os.environ.get("ISSUE_NUMBER", "")
    title = os.environ.get("ISSUE_TITLE", f"Issue {number}")
    mode = os.environ.get("MODE", "worker")
    token = os.environ.get("GITHUB_TOKEN", "")
    policy = load_policy(os.environ.get("POLICY_FILE", ".github/ai-policy.yaml"))
    out = ".ai/output"
    ensure_dir(out)

    issue = {}
    if repo and number and token:
        issue = get_issue(repo, number, token)
        title = issue.get("title") or title
    body = issue.get("body") or ""
    plan = f"""# Worker plan

- Issue: #{number} — {title}
- Mode: {mode}
- Default: dry-run
- Max files: {policy['budgets']['max_files_changed']}
- Max patch lines: {policy['budgets']['max_patch_lines']}
- High-risk changes require human approval.
- Forbidden paths are denied before PR creation.

## Request excerpt

{body[:2000]}
"""
    write_text(os.path.join(out, "plan.md"), plan)

    report = {
        "task_id": f"issue-{number}", "bot": "worker", "mode": mode,
        "status": "dry_run", "risk_level": "unknown", "files_changed": [],
        "patch_lines": 0, "requires_human_review": False,
        "summary": "Plan generated; no worker command configured.",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    create_pr = False
    command = os.environ.get("WORKER_BOT_CMD", "").strip()
    if mode == "plan":
        report["summary"] = "Plan-only mode. No code changes executed."
    elif not command:
        report["summary"] = "WORKER_BOT_CMD is not configured. Dry-run only."
    else:
        minutes = int(policy["budgets"]["max_timeout_minutes"])
        try:
            result = run_command(command, max(60, minutes * 60 - 120))
        except subprocess.TimeoutExpired:
            report.update(status="bot_failed", summary="Worker command timed out.")
            result = None
        if result is None or result.returncode != 0:
            if result is not None:
                report["summary"] = (result.stderr or result.stdout or "Worker failed")[-2000:]
                report["status"] = "bot_failed"
            write_json(os.path.join(out, "report.json"), report)
            write_text(os.path.join(out, "pr-body.md"), build_pr_body(report))
            set_env("create_pr", "false")
            return 1

        files = changed_files()
        lines = patch_line_count(files)
        ok, reason, risk = validate_changed_files(policy, files, lines)
        if not ok:
            git("reset", "--hard", "HEAD")
            git("clean", "-fd", "-e", ".ai")
            report.update(status="policy_violation", summary=reason,
                          files_changed=files, patch_lines=lines, risk_level=risk)
        elif files:
            high = risk == "high"
            report.update(status="patch_ready", files_changed=files, patch_lines=lines,
                          risk_level=risk, requires_human_review=(risk != "low"),
                          summary=f"Worker produced {len(files)} changed file(s).")
            if risk == "high" and repo and number:
                add_labels(repo, number, ["needs-human-review", "risk-high"], token)
            elif risk == "medium" and repo and number:
                add_labels(repo, number, ["needs-human-review", "risk-medium"], token)
            create_pr = True
        else:
            report.update(status="no_changes", risk_level=risk,
                          summary="Worker completed without repository changes.")

    write_json(os.path.join(out, "report.json"), report)
    write_text(os.path.join(out, "pr-body.md"), build_pr_body(report))
    set_env("create_pr", "true" if create_pr else "false")
    return 0


def build_pr_body(report):
    files = "\n".join(f"- {p}" for p in report.get("files_changed", [])) or "- none"
    return f"""## AI Worker Summary

- Status: {report.get('status')}
- Risk: {report.get('risk_level')}
- Human review required: {report.get('requires_human_review')}
- Patch lines: {report.get('patch_lines')}

### Changed files
{files}

### Summary
{report.get('summary')}

Automated changes are untrusted until reviewed. This workflow does not merge PRs.
"""


if __name__ == "__main__":
    raise SystemExit(main())
