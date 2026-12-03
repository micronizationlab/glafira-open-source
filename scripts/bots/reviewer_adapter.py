import os
import subprocess

from common.policy import classify_risk, load_policy
from common.report import ensure_dir, write_text


def main():
    policy = load_policy(os.environ.get("POLICY_FILE", ".github/ai-policy.yaml"))
    base = os.environ.get("BASE_SHA", "")
    head = os.environ.get("HEAD_SHA", "")
    result = subprocess.run(
        ["git", "diff", "--name-only", base, head],
        capture_output=True, text=True, check=True
    )
    files = [line for line in result.stdout.splitlines() if line]
    risk = classify_risk(policy, files)
    lines = ["# Deterministic PR Review", "", f"- Risk classification: {risk}",
             f"- Files reviewed: {len(files)}", ""]
    if risk == "forbidden":
        lines.append("- **Policy violation:** forbidden path changed; do not merge.")
    elif risk == "high":
        lines.append("- Human owner review is mandatory.")
    elif risk == "medium":
        lines.append("- Human review is required; no auto-merge classification.")
    elif risk == "low":
        lines.append("- Paths match the configured low-risk allowlist. Auto-merge remains disabled.")
    if files:
        lines += ["", "## Changed paths"] + [f"- {path}" for path in files]
    ensure_dir(".ai/review")
    write_text(".ai/review/review.md", "\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
