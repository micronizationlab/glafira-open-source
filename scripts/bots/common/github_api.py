import os

import requests

API = "https://api.github.com"


def _headers(token=None):
    token = token or os.environ.get("GITHUB_TOKEN")
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "glafira-bots",
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    return headers


def get_issue(repo, number, token=None):
    response = requests.get(
        f"{API}/repos/{repo}/issues/{number}", headers=_headers(token), timeout=20
    )
    response.raise_for_status()
    return response.json()


def add_labels(repo, number, labels, token=None):
    response = requests.post(
        f"{API}/repos/{repo}/issues/{number}/labels",
        json={"labels": [label for label in labels if label]},
        headers=_headers(token),
        timeout=20,
    )
    response.raise_for_status()
    return response.json()
