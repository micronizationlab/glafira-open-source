#!/usr/bin/env python3
"""Download pinned GitHub source snapshots for the GLAFIRA reusable-block audit."""

from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import hashlib
import io
import json
import os
import re
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

MANIFEST_NAMES = {
    "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json",
    "pyproject.toml", "uv.lock", "requirements.txt", "requirements.lock",
    "go.mod", "go.sum", "pom.xml", "build.gradle", "build.gradle.kts",
    "settings.gradle", "settings.gradle.kts", "gradle.properties",
    "libs.versions.toml", "gradle.lockfile", "verification-metadata.xml",
    "Pipfile.lock", "poetry.lock", "Gemfile.lock", "composer.lock",
    "Makefile", "Dockerfile",
}
LICENSE_NAMES = {"LICENSE", "COPYING", "NOTICE", "COPYRIGHT", "PATENTS"}
MAX_METADATA_FILE = 2 * 1024 * 1024
MAX_METADATA_FILES_PER_REPO = 400
MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024
SELECTED_REPOSITORIES = frozenset({
    "tauri-apps/tauri",
    "bytecodealliance/wasmtime",
    "modelcontextprotocol/python-sdk",
    "journeyapps/zxing-android-embedded",
})


class SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject cross-origin redirects, especially for authenticated API requests."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        old_origin = (old.scheme.lower(), (old.hostname or "").lower(), old.port or 443)
        new_origin = (new.scheme.lower(), (new.hostname or "").lower(), new.port or 443)
        if old_origin != new_origin:
            raise urllib.error.HTTPError(newurl, code, "cross-origin redirect rejected", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def validate_proxy_url(proxy_url: str) -> str:
    parsed = urllib.parse.urlsplit(proxy_url)
    if (
        parsed.scheme != "http" or not parsed.hostname
        or parsed.username or parsed.password or parsed.path not in ("", "/")
        or parsed.query or parsed.fragment
    ):
        raise ValueError("approved proxy must be an http:// CONNECT proxy without embedded credentials")
    return proxy_url


def build_source_opener() -> urllib.request.OpenerDirector:
    """Use direct HTTPS only for the explicitly approved public, SHA-pinned sources."""
    if os.environ.get("GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES") == "1":
        if os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY"):
            raise RuntimeError("direct pinned-source mode and proxy mode are mutually exclusive")
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            SameOriginRedirectHandler(),
        )
    proxy_url = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if os.environ.get("GLAFIRA_REQUIRE_APPROVED_PROXY") == "1" and not proxy_url:
        raise RuntimeError("approved proxy is required unless direct pinned-source mode is explicitly enabled")
    handlers: list[Any] = [SameOriginRedirectHandler()]
    if proxy_url:
        validate_proxy_url(proxy_url)
        os.environ["HTTPS_PROXY"] = proxy_url
        os.environ["https_proxy"] = proxy_url
        os.environ["HTTP_PROXY"] = proxy_url
        os.environ["http_proxy"] = proxy_url
        os.environ["NO_PROXY"] = ""
        os.environ["no_proxy"] = ""
        handlers.insert(0, urllib.request.ProxyHandler({"https": proxy_url, "http": proxy_url}))
    return urllib.request.build_opener(*handlers)


def request_bytes(url: str, token: str | None = None, timeout: int = 120) -> bytes:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "api.github.com":
        raise ValueError("authenticated metadata requests must use api.github.com HTTPS")
    headers = {"User-Agent": "GLAFIRA-Portfolio-Source-Catalog/1.0"}
    if token and os.environ.get("GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES") != "1":
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    opener = build_source_opener()
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            if attempt < 3:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"request failed after retries: {url}: {last_error}")


def request_json(url: str, token: str) -> dict[str, Any]:
    return json.loads(request_bytes(url, token=token).decode("utf-8"))


def is_license_file(name: str) -> bool:
    upper = name.upper()
    return any(
        upper == prefix
        or upper.startswith(prefix + ".")
        or upper.startswith(prefix + "_")
        or upper.startswith(prefix + "-")
        for prefix in LICENSE_NAMES
    )


def verify_gzip_integrity(path: Path) -> None:
    """Read the complete compressed stream so gzip trailer/CRC errors are detected."""
    with gzip.open(path, "rb") as stream:
        while stream.read(1024 * 1024):
            pass


def metadata_member_priority(member: tarfile.TarInfo) -> tuple[int, int, str]:
    """Keep root notices and dependency manifests ahead of deep vendored notices."""
    if not member.isfile():
        return (99, 0, member.name)
    parts = PurePosixPath(member.name).parts
    if len(parts) < 2:
        return (99, 0, member.name)
    relative = PurePosixPath(*parts[1:])
    selected, kind = is_metadata_file(relative)
    if not selected:
        return (99, 0, member.name)
    depth = len(relative.parts)
    if kind == "license":
        priority = 0 if depth == 1 else 3 if depth == 2 else 5
    elif kind == "manifest":
        priority = 1 if depth == 1 else 2 if depth == 2 else 4
    else:
        priority = 6
    return (priority, depth, member.name)


def is_metadata_file(relative: PurePosixPath) -> tuple[bool, str]:
    basename = relative.name
    if is_license_file(basename):
        return True, "license"
    if basename in MANIFEST_NAMES:
        return True, "manifest"
    if basename == "README.md" and len(relative.parts) <= 2:
        return True, "readme"
    return False, ""


def resolve_source_revision(
    repository: str,
    candidate: dict[str, Any],
    repo_data: dict[str, Any],
    token: str,
) -> tuple[str | None, str, str, dict[str, Any]]:
    """Resolve an immutable annotated or lightweight Git tag; branch refs are rejected."""
    default_branch = repo_data.get("default_branch")
    requested_ref = candidate.get("ref")
    expected_sha = candidate.get("commit_sha")
    if (
        not isinstance(requested_ref, str)
        or not requested_ref
        or not re.fullmatch(r"[A-Za-z0-9._+-]+", requested_ref)
        or not isinstance(expected_sha, str)
        or not re.fullmatch(r"[0-9a-f]{40}", expected_sha)
    ):
        raise RuntimeError(f"{repository}: an exact tag name and immutable commit SHA are required")
    encoded_ref = urllib.parse.quote(requested_ref, safe="")
    tag_ref = request_json(
        f"https://api.github.com/repos/{repository}/git/ref/tags/{encoded_ref}", token
    )
    if tag_ref.get("ref") != f"refs/tags/{requested_ref}":
        raise RuntimeError(f"{repository}@{requested_ref}: GitHub did not return the exact tag ref")
    target = tag_ref.get("object") or {}
    for _ in range(4):
        object_type = target.get("type")
        object_sha = target.get("sha")
        if object_type == "commit":
            commit_sha = object_sha
            break
        if object_type != "tag" or not isinstance(object_sha, str):
            raise RuntimeError(f"{repository}@{requested_ref}: tag does not resolve to a commit")
        tag_object = request_json(
            f"https://api.github.com/repos/{repository}/git/tags/{object_sha}", token
        )
        target = tag_object.get("object") or {}
    else:
        raise RuntimeError(f"{repository}@{requested_ref}: annotated tag nesting limit exceeded")
    if not isinstance(commit_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", commit_sha):
        raise RuntimeError(f"{repository}@{requested_ref}: tag resolved to an invalid commit SHA")
    if commit_sha != expected_sha:
        raise RuntimeError(
            f"{repository}@{requested_ref}: immutable SHA mismatch "
            f"(expected {expected_sha}, received {commit_sha})"
        )
    commit_data = request_json(
        f"https://api.github.com/repos/{repository}/commits/{commit_sha}", token
    )
    if commit_data.get("sha") != expected_sha:
        raise RuntimeError(f"{repository}@{requested_ref}: commit metadata SHA mismatch")
    return default_branch, requested_ref, commit_sha, commit_data


def validate_selection_catalog(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    if catalog.get("selection_only") is not True:
        raise ValueError("refusing to acquire a research catalogue; selection_only=true is required")
    candidates = catalog.get("sources", [])
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("selected acquisition manifest has no source repositories")
    repositories = [item.get("repository") for item in candidates]
    if len(repositories) != len(set(repositories)):
        raise ValueError("selected acquisition manifest contains duplicate repositories")
    if set(repositories) != SELECTED_REPOSITORIES or len(repositories) != len(SELECTED_REPOSITORIES):
        raise ValueError("selected acquisition manifest differs from the four-repository allowlist")
    if any(
        not isinstance(item.get("ref"), str)
        or not isinstance(item.get("commit_sha"), str)
        or not re.fullmatch(r"[0-9a-f]{40}", item["commit_sha"])
        for item in candidates
    ):
        raise ValueError("every selected source must pin an exact tag and 40-character commit SHA")
    return candidates

def download_repository(candidate: dict[str, str], output: Path, token: str) -> dict[str, Any]:
    repository = candidate["repository"]
    slug = repository.replace("/", "__")
    repo_data = request_json(f"https://api.github.com/repos/{repository}", token)
    default_branch, requested_ref, commit_sha, commit_data = resolve_source_revision(
        repository, candidate, repo_data, token
    )
    expected_sha = candidate["commit_sha"]

    archive_url = f"https://codeload.github.com/{repository}/tar.gz/{commit_sha}"
    archive_path = output / "sources" / f"{slug}-{commit_sha[:12]}.tar.gz"
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    size = 0
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            request = urllib.request.Request(
                archive_url,
                headers={"User-Agent": "GLAFIRA-Portfolio-Source-Catalog/1.0"},
            )
            if urllib.parse.urlsplit(archive_url).hostname != "codeload.github.com":
                raise ValueError("source archive URL must use codeload.github.com")
            opener = build_source_opener()
            with opener.open(request, timeout=600) as response, archive_path.open("wb") as stream:
                while chunk := response.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_ARCHIVE_BYTES:
                        raise RuntimeError(f"{repository}: archive exceeds 2 GiB safety limit")
                    digest.update(chunk)
                    stream.write(chunk)
            verify_gzip_integrity(archive_path)
            last_error = None
            break
        except (urllib.error.URLError, TimeoutError, OSError, EOFError, tarfile.TarError) as error:
            last_error = error
            try:
                archive_path.unlink(missing_ok=True)
            except OSError:
                pass
            size = 0
            digest = hashlib.sha256()
            if attempt < 3:
                time.sleep(2 ** attempt)
    if last_error:
        raise RuntimeError(f"{repository}: archive download failed: {last_error}")

    metadata_root = output / "metadata" / slug
    metadata_root.mkdir(parents=True, exist_ok=True)
    license_files: list[str] = []
    manifest_files: list[str] = []
    readme_files: list[str] = []
    extracted = 0
    eligible_metadata_count = 0
    with tarfile.open(archive_path, mode="r:gz") as archive:
        members = archive.getmembers()
        if not members:
            raise RuntimeError(f"{repository}: empty source archive")
        members.sort(key=metadata_member_priority)
        for candidate_member in members:
            if not candidate_member.isfile() or candidate_member.size > MAX_METADATA_FILE:
                continue
            candidate_parts = PurePosixPath(candidate_member.name).parts
            if len(candidate_parts) < 2:
                continue
            candidate_relative = PurePosixPath(*candidate_parts[1:])
            if is_metadata_file(candidate_relative)[0]:
                eligible_metadata_count += 1
        for member in members:
            if not member.isfile() or member.size > MAX_METADATA_FILE:
                continue
            parts = PurePosixPath(member.name).parts
            if len(parts) < 2:
                continue
            relative = PurePosixPath(*parts[1:])
            if relative.is_absolute() or ".." in relative.parts:
                continue
            selected, kind = is_metadata_file(relative)
            if not selected or extracted >= MAX_METADATA_FILES_PER_REPO:
                continue
            source = archive.extractfile(member)
            if source is None:
                continue
            destination = metadata_root.joinpath(*relative.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read(MAX_METADATA_FILE + 1))
            extracted += 1
            relative_text = relative.as_posix()
            if kind == "license":
                license_files.append(relative_text)
            elif kind == "manifest":
                manifest_files.append(relative_text)
            else:
                readme_files.append(relative_text)

    license_data = repo_data.get("license") or {}
    return {
        "repository": repository,
        "category": candidate.get("category"),
        "reason": candidate.get("reason"),
        "html_url": repo_data.get("html_url"),
        "description": repo_data.get("description"),
        "default_branch": default_branch,
        "requested_ref": requested_ref,
        "expected_commit_sha": expected_sha,
        "commit_sha": commit_sha,
        "commit_url": commit_data.get("html_url"),
        "archived": bool(repo_data.get("archived")),
        "pushed_at": repo_data.get("pushed_at"),
        "license_spdx_id": license_data.get("spdx_id"),
        "license_name": license_data.get("name"),
        "license_api_url": license_data.get("url"),
        "archive_url": archive_url,
        "archive_file": str(archive_path.relative_to(output)),
        "archive_size_bytes": size,
        "archive_sha256": digest.hexdigest(),
        "extracted_license_files": sorted(license_files),
        "extracted_manifest_files": sorted(manifest_files),
        "extracted_readme_files": sorted(readme_files),
        "metadata_file_count": extracted,
        "metadata_file_limit": MAX_METADATA_FILES_PER_REPO,
        "metadata_candidate_count": eligible_metadata_count,
        "metadata_truncated": eligible_metadata_count > MAX_METADATA_FILES_PER_REPO,
        "acquisition_status": "downloaded",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    if os.environ.get("GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES") != "1" and not token:
        raise SystemExit("GITHUB_TOKEN is required unless direct public pinned-source mode is enabled")

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    try:
        candidates = validate_selection_catalog(catalog)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    args.output.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, Any]] = []
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 6))) as pool:
        futures = {
            pool.submit(download_repository, candidate, args.output, token): candidate
            for candidate in candidates
        }
        for future in concurrent.futures.as_completed(futures):
            candidate = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(
                    f"DOWNLOADED {result['repository']}@{result['commit_sha'][:12]} "
                    f"{result['archive_size_bytes']} bytes {result['archive_sha256']}"
                )
            except Exception as error:
                message = f"{candidate['repository']}: {error}"
                errors.append(message)
                print(f"FAILED {message}")

    results.sort(key=lambda item: item["repository"])
    inventory = {
        "schema_version": 1,
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "catalog_snapshot_date": catalog.get("snapshot_date"),
        "catalog_source_count": len(candidates),
        "downloaded_count": len(results),
        "failed_count": len(errors),
        "sources": results,
        "errors": sorted(errors),
        "license_policy": (
            "GitHub SPDX metadata and extracted license files are evidence only. "
            "Unknown/non-standard licenses remain unknown and require manual review."
        ),
    }
    inventory_path = args.output / "inventory.json"
    inventory_path.write_text(
        json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if errors:
        raise SystemExit(f"{len(errors)} source repositories failed acquisition; see inventory.json")
    print(
        f"PASS: downloaded {len(results)} source repositories; "
        f"total bytes={sum(item['archive_size_bytes'] for item in results)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
