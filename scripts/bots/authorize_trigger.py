import json
import os
import sys

import requests
import yaml

API = "https://api.github.com"
ALLOWED_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}
FORBIDDEN_ACTORS = {"github-actions[bot]", "dependabot[bot]"}


def main():
    event_path = os.environ["GITHUB_EVENT_PATH"]
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ.get("GITHUB_TOKEN", "")
    policy_path = os.environ.get("POLICY_FILE", ".github/ai-policy.yaml")
    with open(policy_path, encoding="utf-8") as stream:
        policy = yaml.safe_load(stream) or {}
    with open(event_path, encoding="utf-8") as stream:
        event = json.load(stream)

    event_name = os.environ.get("GITHUB_EVENT_NAME")
    actor = (event.get("sender") or {}).get("login", "")
    if not actor or actor in set(policy.get("forbidden_actors", FORBIDDEN_ACTORS)):
        return deny("missing or forbidden actor")

    if event_name == "issue_comment":
        comment = event.get("comment") or {}
        association = comment.get("author_association", "")
        comment_lines = (comment.get("body") or "").strip().splitlines()
        command = comment_lines[0].split(" ", 1)[0] if comment_lines else ""
        if association not in set(policy.get("allowed_actor_associations", ALLOWED_ASSOCIATIONS)):
            return deny("comment author is not authorized")
        if command not in set(policy.get("allowed_commands", [])):
            return deny("unsupported command")
        if (event.get("issue") or {}).get("pull_request"):
            return deny("commands on pull requests are not accepted")
        print(f"mode={'plan' if command == '/plan' else 'worker' if command == '/worker' else 'control'}")
        print("authorized=true")
        return 0

    if event_name == "issues":
        if event.get("action") != "labeled" or (event.get("issue") or {}).get("pull_request"):
            return deny("not an issue label event")
        label = ((event.get("label") or {}).get("name") or "")
        if label not in set(policy.get("allowed_trigger_labels", [])):
            return deny("label is not an allowed trigger")
        response = requests.get(
            f"{API}/repos/{repo}/collaborators/{actor}/permission",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=20,
        )
        if response.status_code != 200:
            return deny("could not verify label actor repository permission")
        permission = response.json().get("permission")
        if permission not in {"admin", "maintain", "write"}:
            return deny("label actor lacks write-level repository permission")
        print(f"mode={'plan' if label == 'ai-plan' else 'worker'}")
        print("authorized=true")
        return 0

    return deny("unsupported event")


def deny(reason):
    print(f"Trigger denied: {reason}", file=sys.stderr)
    print("authorized=false")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
