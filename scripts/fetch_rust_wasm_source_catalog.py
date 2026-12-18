#!/usr/bin/env python3
"""Acquire bounded source archives for the isolated Rust/Wasm candidate catalogue."""
from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import hashlib
import json
import os
import tarfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024
MAX_METADATA_BYTES = 1024 * 1024
MAX_METADATA_FILES = 400
MAX_LICENSE_FILES = 200
MAX_SCANNED_MEMBERS = 10000
MAX_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
LICENSE_PREFIXES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "PATENTS")
MANIFEST_NAMES = {
    "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json",
    "pnpm-lock.yaml", "yarn.lock", "pyproject.toml", "requirements.txt",
    "go.mod", "go.sum", "Makefile", "CMakeLists.txt", "gradle.lockfile",
    "verification-metadata.xml", "Pipfile.lock", "poetry.lock", "uv.lock",
    "Gemfile.lock", "composer.lock", "libs.versions.toml", "requirements.lock",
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
    return parts[0].lower(), parts[1].lower()


def safe_metadata_path(name: str) -> PurePosixPath | None:
    posix = PurePosixPath(name)
    windows = PureWindowsPath(name)
    parts = posix.parts
    if (
        len(parts) < 2
        or posix.is_absolute()
        or windows.drive
        or "\\" in name
        or ".." in parts
        or ".." in windows.parts
    ):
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


class SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects that could forward authenticated GitHub requests off-origin."""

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
        or parsed.username or parsed.password or parsed.query or parsed.fragment
    ):
        raise ValueError(
            "urllib requires an owner-approved http:// CONNECT proxy without embedded credentials; "
            "TLS-to-proxy URLs are not supported by this transport"
        )
    return proxy_url


def build_source_opener() -> urllib.request.OpenerDirector:
    proxy_url = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if os.environ.get("GLAFIRA_REQUIRE_APPROVED_PROXY") == "1" and not proxy_url:
        raise RuntimeError("approved proxy is required but not configured")
    handlers: list[Any] = [SameOriginRedirectHandler()]
    if proxy_url:
        validate_proxy_url(proxy_url)
        handlers.insert(0, urllib.request.ProxyHandler({"https": proxy_url}))
    return urllib.request.build_opener(*handlers)


def request_json(url: str, token: str | None) -> dict[str, Any]:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "api.github.com":
        raise ValueError("GitHub API request must use the exact HTTPS api.github.com origin")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with build_source_opener().open(request, timeout=30) as response:
        payload = response.read(MAX_METADATA_BYTES + 1)
    if len(payload) > MAX_METADATA_BYTES:
        raise ValueError("GitHub API response exceeds metadata size limit")
    return json.loads(payload.decode("utf-8"))


def download_archive(url: str, destination: Path, token: str | None) -> tuple[int, str]:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "codeload.github.com":
        raise ValueError("source archive must use the exact HTTPS codeload.github.com origin")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    total = 0
    try:
        with build_source_opener().open(request, timeout=60) as response, destination.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ARCHIVE_BYTES:
                    raise ValueError(f"archive exceeds {MAX_ARCHIVE_BYTES} byte safety cap")
                digest.update(chunk)
                target.write(chunk)
        verify_gzip_integrity(destination)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return total, digest.hexdigest()


def verify_gzip_integrity(path: Path) -> None:
    """Read the entire gzip stream so truncated trailers and CRC errors fail."""
    import gzip

    with gzip.open(path, "rb") as stream:
        while stream.read(1024 * 1024):
            pass


def license_status(spdx_id: str | None, license_files: list[str]) -> str:
    if isinstance(spdx_id, str) and spdx_id.strip() and spdx_id.upper() != "NOASSERTION":
        return "spdx_reported_unreviewed"
    if license_files:
        return "license_file_present_unreviewed"
    return "UNKNOWN"


def metadata_member_priority(member: tarfile.TarInfo) -> tuple[int, int, str]:
    if not member.isfile():
        return (99, 0, member.name)
    relative = safe_metadata_path(member.name)
    if relative is None:
        return (99, 0, member.name)
    kind = metadata_kind(relative)
    if not kind:
        return (99, 0, member.name)
    depth = len(relative.parts)
    if kind == "license":
        priority = 0 if depth == 1 else 3 if depth == 2 else 5
    elif kind == "manifest":
        priority = 1 if depth == 1 else 2 if depth == 2 else 4
    else:
        priority = 6
    return (priority, depth, member.name)


def extract_metadata(
    archive_path: Path, destination: Path
) -> tuple[dict[str, list[str]], dict[str, object]]:
    found = {"license": [], "manifest": [], "readme": []}
    candidates = {"license": 0, "manifest": 0, "readme": 0}
    digests: list[dict[str, object]] = []
    other_count = 0
    scanned = 0
    uncompressed_bytes = 0
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getmembers()
        for member in members:
            scanned += 1
            uncompressed_bytes += max(0, member.size)
            if scanned > MAX_SCANNED_MEMBERS:
                raise ValueError("archive exceeds metadata member scan limit")
            if uncompressed_bytes > MAX_UNCOMPRESSED_BYTES:
                raise ValueError("archive exceeds metadata decompression scan limit")
            if not member.isfile() or member.size > MAX_METADATA_BYTES:
                continue
            relative = safe_metadata_path(member.name)
            if relative is None:
                continue
            kind = metadata_kind(relative)
            if kind:
                candidates[kind] += 1
        members.sort(key=metadata_member_priority)
        for member in members:
            if not member.isfile() or member.size > MAX_METADATA_BYTES:
                continue
            relative = safe_metadata_path(member.name)
            if relative is None:
                continue
            kind = metadata_kind(relative)
            if not kind:
                continue
            if kind == "license" and len(found["license"]) >= MAX_LICENSE_FILES:
                continue
            if kind != "license" and other_count >= MAX_METADATA_FILES:
                continue
            source = archive.extractfile(member)
            if source is None:
                continue
            target = destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = source.read(MAX_METADATA_BYTES + 1)
            target.write_bytes(raw)
            found[kind].append(relative.as_posix())
            digests.append({"path": relative.as_posix(), "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
            if kind != "license":
                other_count += 1
    for values in found.values():
        values.sort()
    stats: dict[str, object] = {
        "metadata_file_count": sum(len(values) for values in found.values()),
        "metadata_file_limit": MAX_METADATA_FILES,
        "license_file_limit": MAX_LICENSE_FILES,
        "metadata_candidate_count": sum(candidates.values()),
        "license_candidate_count": candidates["license"],
        "manifest_candidate_count": candidates["manifest"],
        "readme_candidate_count": candidates["readme"],
        "license_truncated": candidates["license"] > MAX_LICENSE_FILES,
        "manifest_truncated": candidates["manifest"] + candidates["readme"] > MAX_METADATA_FILES,
        "metadata_truncated": (
            candidates["license"] > MAX_LICENSE_FILES
            or candidates["manifest"] + candidates["readme"] > MAX_METADATA_FILES
        ),
        "metadata_file_digests": sorted(digests, key=lambda item: str(item["path"])),
    }
    return found, stats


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
    extracted, metadata_stats = extract_metadata(archive_path, metadata_path)
    license_data = metadata.get("license") or {}
    license_state = license_status(license_data.get("spdx_id"), extracted["license"])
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
        "license_status": license_state,
        "archive_url": archive_url,
        "archive_file": str(archive_path.relative_to(output)),
        "archive_size_bytes": size,
        "archive_sha256": digest,
        "extracted_license_files": extracted["license"],
        "extracted_manifest_files": extracted["manifest"],
        "extracted_readme_files": extracted["readme"],
        **metadata_stats,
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
    identities = [parse_github_repository(item["repository"]) for item in candidates]
    if len(set(identities)) != len(identities):
        raise SystemExit("catalog contains duplicate canonical GitHub repositories")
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
