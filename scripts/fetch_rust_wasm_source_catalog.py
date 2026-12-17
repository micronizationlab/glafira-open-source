#!/usr/bin/env python3
"""Acquire bounded source archives for the isolated Rust/Wasm candidate catalogue."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import tarfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024
MAX_METADATA_BYTES = 1024 * 1024
MAX_METADATA_FILES = 200
LICENSE_PREFIXES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "PATENTS")
MANIFEST_NAMES = {
    "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json",
    "pnpm-lock.yaml", "yarn.lock", "pyproject.toml", "requirements.txt",
    "go.mod", "go.sum", "Makefile", "CMakeLists.txt",
}
README_NAMES = {"README", "README.md", "README.rst", "README.txt"}
USER_AGENT = "GLAFIRA-Rust-Wasm-Source-Acquisition/1.0"


def parse_github_repository(repository: str) -> tuple[str, str]:
    parsed = urllib.parse.urlsplit(repository)
    if parsed.scheme != "https" or parsed.hostname != "github.com" or parsed.username or parsed.password:
        raise ValueError("candidate must be a public GitHub HTTPS repository URL")
    parts = [part for part in parsed.path.strip("/").removesuffix(".git").split("/") if part]
    if len(parts) != 2 or parsed.query or parsed.fragment:
        raise ValueError("candidate must be exactly https://github.com/owner/repository")
    return parts[0], parts[1]


def safe_metadata_path(name: str) -> PurePosixPath | None:
    parts = PurePosixPath(name).parts
    if len(parts) < 2 or PurePosixPath(name).is_absolute() or ".." in parts:
        return None
    return PurePosixPath(*parts[1:])


def metadata_kind(path: PurePosixPath) -> str | None:
    name = path.name
    upper = name.upper()
    if any(
        upper == prefix
        or upper.startswith(prefix + ".")
        or upper.startswith(prefix + "_")
        or upper.startswith(prefix + "-")
        for prefix in LICENSE_PREFIXES
    ):
        return "license"
    if name in MANIFEST_NAMES:
        return "manifest"
    if name in README_NAMES:
        return "readme"
    return None


def request_json(url: str, token: str | None) -> dict[str, Any]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def download_archive(url: str, destination: Path, token: str | None) -> tuple[int, str]:
    headers = {"User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    digest = hashlib.sha256()
    total = 0
    with urllib.request.urlopen(request, timeout=60) as response, destination.open("wb") as target:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_ARCHIVE_BYTES:
                raise ValueError(f"archive exceeds {MAX_ARCHIVE_BYTES} byte safety cap")
            digest.update(chunk)
            target.write(chunk)
    return total, digest.hexdigest()


def extract_metadata(archive_path: Path, destination: Path) -> dict[str, list[str]]:
    found = {"license": [], "manifest": [], "readme": []}
    count = 0
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive:
            if not member.isfile() or member.size > MAX_METADATA_BYTES:
                continue
            relative = safe_metadata_path(member.name)
            if relative is None:
                continue
            kind = metadata_kind(relative)
            if not kind or count >= MAX_METADATA_FILES:
                continue
            source = archive.extractfile(member)
            if source is None:
                continue
            target = destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read(MAX_METADATA_BYTES + 1))
            found[kind].append(relative.as_posix())
            count += 1
    for values in found.values():
        values.sort()
    return found


def acquire(candidate: dict[str, Any], output: Path, token: str | None) -> dict[str, Any]:
    owner, repo = parse_github_repository(candidate["repository"])
    metadata = request_json(f"https://api.github.com/repos/{owner}/{repo}", token)
    default_branch = metadata.get("default_branch")
    if not isinstance(default_branch, str) or not default_branch or default_branch.startswith("-"):
        raise ValueError("GitHub did not return a valid default branch")
    branch_data = request_json(
        f"https://api.github.com/repos/{owner}/{repo}/commits/{urllib.parse.quote(default_branch, safe='')}",
        token,
    )
    commit_sha = branch_data.get("sha")
    if not isinstance(commit_sha, str) or len(commit_sha) not in (40, 64):
        raise ValueError("GitHub did not return an exact commit SHA")
    archive_url = f"https://codeload.github.com/{owner}/{repo}/tar.gz/{commit_sha}"
    slug = f"{owner}-{repo}".replace("/", "-")
    archive_path = output / "sources" / f"{slug}-{commit_sha[:12]}.tar.gz"
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    size, digest = download_archive(archive_url, archive_path, None)
    metadata_path = output / "metadata" / f"{slug}-{commit_sha[:12]}"
    extracted = extract_metadata(archive_path, metadata_path)
    license_data = metadata.get("license") or {}
    license_status = "identified" if license_data.get("spdx_id") or extracted["license"] else "UNKNOWN"
    return {
        "repository": candidate["repository"],
        "category": candidate.get("category"),
        "reason": candidate.get("reason"),
        "default_branch": default_branch,
        "commit_sha": commit_sha,
        "commit_url": branch_data.get("html_url"),
        "archived": bool(metadata.get("archived")),
        "pushed_at": metadata.get("pushed_at"),
        "license_spdx_id": license_data.get("spdx_id"),
        "license_name": license_data.get("name"),
        "license_status": license_status,
        "archive_url": archive_url,
        "archive_file": str(archive_path.relative_to(output)),
        "archive_size_bytes": size,
        "archive_sha256": digest,
        "extracted_license_files": extracted["license"],
        "extracted_manifest_files": extracted["manifest"],
        "extracted_readme_files": extracted["readme"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    candidates = catalog.get("sources", [])
    if len(candidates) != 7:
        raise SystemExit(f"catalog must contain exactly seven candidates; found {len(candidates)}")
    args.output.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 4))) as pool:
        futures = {pool.submit(acquire, item, args.output, token): item for item in candidates}
        for future in concurrent.futures.as_completed(futures):
            candidate = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(f"DOWNLOADED {result['repository']}@{result['commit_sha'][:12]} {result['archive_size_bytes']} bytes {result['archive_sha256']}")
            except Exception as error:
                errors.append(f"{candidate['repository']}: {error}")
                print(f"FAILED {candidate['repository']}: {error}")
    results.sort(key=lambda item: item["repository"])
    inventory = {
        "schema_version": 1,
        "source_catalog": catalog.get("purpose"),
        "catalog_source_count": len(candidates),
        "downloaded_count": len(results),
        "failed_count": len(errors),
        "sources": results,
        "errors": sorted(errors),
        "license_policy": "UNKNOWN means no SPDX metadata or extracted license file was found; no license is inferred.",
        "acquired_at": datetime.now(timezone.utc).isoformat(),
    }
    (args.output / "inventory.json").write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if errors or len(results) != len(candidates):
        raise SystemExit(f"{len(errors)} of {len(candidates)} source downloads failed; see inventory.json")
    print(f"PASS: downloaded all {len(results)} Rust/Wasm candidate repositories")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
