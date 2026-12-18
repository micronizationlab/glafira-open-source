#!/usr/bin/env python3
"""Acquire bounded, pinned source archives for Android peripheral candidates.

No source is extracted, built, installed or executed.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import BinaryIO

MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
MAX_API_BYTES = 2 * 1024 * 1024
TIMEOUT_SECONDS = 30
USER_AGENT = "GLAFIRA-Android-Peripheral-Source-Acquisition/1.0"

def read_limited(stream: BinaryIO, limit: int) -> bytes:
    chunks = bytearray()
    while True:
        chunk = stream.read(min(1024 * 1024, limit + 1 - len(chunks)))
        if not chunk:
            break
        chunks.extend(chunk)
        if len(chunks) > limit:
            raise ValueError("download exceeds configured size limit")
    return bytes(chunks)

def request_bytes(url: str, limit: int, token: str | None = None) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if "api.github.com/" in url:
        headers["Accept"] = "application/vnd.github+json"
    if token and "api.github.com/" in url:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            length = response.headers.get("Content-Length")
            if length and int(length) > limit:
                raise ValueError("declared download size exceeds configured limit")
            return read_limited(response, limit)
    except urllib.error.URLError as exc:
        raise RuntimeError("source acquisition request failed: " + str(exc)) from exc

def fetch_json(url: str, token: str | None = None) -> dict:
    payload = request_bytes(url, MAX_API_BYTES, token)
    value = json.loads(payload.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("GitHub API response must be a JSON object")
    return value

def validate_repository(value: str) -> str:
    parts = value.split("/")
    if (
        len(parts) != 2
        or any(part in {"", ".", ".."} for part in parts)
        or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts)
    ):
        raise ValueError("invalid repository identifier: " + value)
    return value

def license_paths(archive: bytes) -> list[str]:
    found: list[str] = []
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        for info in bundle.infolist():
            path = info.filename
            parts = Path(path).parts
            if path.startswith("/") or ".." in parts:
                raise ValueError("unsafe archive path detected")
            basename = parts[-1].lower() if parts else ""
            if basename.startswith(("license", "copying", "notice")):
                found.append(path)
    return sorted(set(found))

def acquire_one(source: dict, output_dir: Path, token: str | None) -> dict:
    repository = validate_repository(str(source["repository"]))
    metadata = fetch_json("https://api.github.com/repos/" + repository, token)
    branch = metadata.get("default_branch")
    if not isinstance(branch, str) or not branch:
        raise ValueError("repository has no default branch: " + repository)
    encoded_branch = urllib.parse.quote(branch, safe="")
    commit = fetch_json("https://api.github.com/repos/" + repository + "/commits/" + encoded_branch, token)
    commit_sha = commit.get("sha")
    if not isinstance(commit_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", commit_sha):
        raise ValueError("invalid resolved commit SHA: " + repository)
    archive_url = "https://codeload.github.com/" + repository + "/zip/" + commit_sha
    archive = request_bytes(archive_url, MAX_ARCHIVE_BYTES)
    digest = hashlib.sha256(archive).hexdigest()
    licenses = license_paths(archive)
    slug = repository.replace("/", "__")
    archive_name = slug + "-" + commit_sha[:12] + ".zip"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / archive_name).write_bytes(archive)
    api_license = metadata.get("license") or {}
    spdx = api_license.get("spdx_id") if isinstance(api_license, dict) else None
    return {
        "repository": repository,
        "purpose": source.get("purpose"),
        "default_branch": branch,
        "commit_sha": commit_sha,
        "archive_file": archive_name,
        "archive_url": archive_url,
        "archive_size_bytes": len(archive),
        "archive_sha256": digest,
        "github_license_spdx_candidate": spdx or "UNKNOWN",
        "expected_license_spdx_from_manifest": source.get("expected_license_spdx"),
        "license_paths_in_archive": licenses,
        "expected_license_path": source.get("expected_license_path"),
        "archived": bool(metadata.get("archived", False)),
        "source_only": True,
        "executed": False,
    }

def acquire(manifest_path: Path, output_dir: Path, token: str | None = None) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sources = manifest.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("manifest must contain a non-empty sources array")
    records = [acquire_one(item, output_dir, token) for item in sources]
    inventory = {
        "schema_version": 1,
        "source_manifest": str(manifest_path),
        "archive_size_limit_bytes": MAX_ARCHIVE_BYTES,
        "source_count": len(records),
        "records": records,
        "execution_policy": "source acquisition only; no extraction, build, install or execution",
    }
    (output_dir / "inventory.json").write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return inventory

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, default=Path("experiments/android-peripheral-source-catalog/manifest.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("out/android-peripheral-source-cache"))
    args = parser.parse_args()
    try:
        inventory = acquire(args.manifest, args.output_dir, os.environ.get("GITHUB_TOKEN"))
    except Exception as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 1
    print(json.dumps({"source_count": inventory["source_count"], "output_dir": str(args.output_dir)}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
