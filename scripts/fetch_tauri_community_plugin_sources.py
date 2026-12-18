#!/usr/bin/env python3
"""Acquire public Tauri community plugin sources without executing repository code."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024
MAX_METADATA_FILE = 1024 * 1024
MAX_METADATA_FILES = 400
MAX_LICENSE_FILES = 200
MAX_SCANNED_MEMBERS = 10000
MAX_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
COMMAND_TIMEOUT_SECONDS = 600
USER_AGENT = "GLAFIRA-source-acquisition/1.0"
LICENSE_PREFIXES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "PATENTS")
MANIFEST_NAMES = {
    "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json",
    "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock",
    "pyproject.toml", "requirements.txt", "setup.py", "setup.cfg",
    "gradle.properties", "settings.gradle", "settings.gradle.kts",
    "build.gradle", "build.gradle.kts", "AndroidManifest.xml",
    "Package.swift", "go.mod", "go.sum", "gradle.lockfile", "verification-metadata.xml",
    "Pipfile.lock", "poetry.lock", "uv.lock", "Gemfile.lock", "composer.lock",
    "libs.versions.toml", "requirements.lock",
}
README_NAMES = {"README", "README.md", "README.MD", "README.rst", "README.txt"}


def canonical_repository_url(source_url: str) -> tuple[str, str]:
    parsed = urllib.parse.urlsplit(source_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("source URL must be public HTTPS without embedded credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("source URL must not contain query or fragment")
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise ValueError("source URL must identify an owner/group and repository")
    if parts[0] in {"tree", "blob", "raw", "releases"}:
        raise ValueError("source URL is not a repository URL")
    owner_repo = parts[:2]
    remainder = parts[2:]
    subpath = ""
    if remainder and remainder[0] in {"tree", "blob"}:
        if len(remainder) >= 2:
            subpath = "/".join(remainder[2:])
    elif remainder:
        # GitLab-style package paths are not accepted unless explicitly marked
        # with /-/tree/<ref>/<path>; preserve unknown suffixes for manual review.
        marker = remainder.index("-") if "-" in remainder else -1
        if marker >= 0 and marker + 2 < len(remainder) and remainder[marker + 1] in {"tree", "blob"}:
            subpath = "/".join(remainder[marker + 3:])
        else:
            raise ValueError("unrecognized repository subpath; preserve source URL and review")
    host = parsed.hostname.lower()
    remote = f"https://{host}/{'/'.join(owner_repo)}"
    if not remote.endswith(".git"):
        remote += ".git"
    return remote, subpath


def parse_default_head(output: str) -> tuple[str, str]:
    branch = None
    head_sha = None
    for line in output.splitlines():
        fields = line.split()
        if len(fields) == 3 and fields[0] == "ref:" and fields[2] == "HEAD":
            ref = fields[1]
            if not ref.startswith("refs/heads/"):
                raise ValueError("remote HEAD is not a branch")
            branch = ref.removeprefix("refs/heads/")
        elif len(fields) >= 2 and fields[-1] == "HEAD":
            head_sha = fields[0]
    if not branch or not head_sha or not re.fullmatch(r"[0-9a-fA-F]{40,64}", head_sha):
        raise ValueError("could not resolve exact default branch and HEAD commit")
    return branch, head_sha.lower()


def metadata_kind(path: PurePosixPath) -> str | None:
    name = path.name
    upper = name.upper()
    if any(upper == prefix or upper.startswith(prefix + ".") or upper.startswith(prefix + "_") or upper.startswith(prefix + "-") for prefix in LICENSE_PREFIXES):
        return "license"
    if name in MANIFEST_NAMES:
        return "manifest"
    if name in README_NAMES:
        return "readme"
    return None


class SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects that could forward an authenticated API request off-origin."""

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


def _run_git(args: list[str], cwd: Path | None, env: dict[str, str]) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, env=env, check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, timeout=COMMAND_TIMEOUT_SECONDS,
    )
    return result.stdout


def github_metadata(remote_url: str, token: str | None) -> dict[str, Any]:
    parsed = urllib.parse.urlsplit(remote_url)
    if parsed.hostname != "github.com":
        return {"metadata_provider": "git-only", "license_spdx_id": None, "license_name": None, "archived": None, "pushed_at": None}
    parts = [p for p in parsed.path.strip("/").removesuffix(".git").split("/") if p]
    if len(parts) != 2:
        return {"metadata_provider": "github-api-unavailable", "license_spdx_id": None, "license_name": None, "archived": None, "pushed_at": None}
    request = urllib.request.Request(
        f"https://api.github.com/repos/{parts[0]}/{parts[1]}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT, **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    try:
        with build_source_opener().open(request, timeout=30) as response:
            payload = json.load(response)
        license_data = payload.get("license") or {}
        return {
            "metadata_provider": "github-api",
            "license_spdx_id": license_data.get("spdx_id"),
            "license_name": license_data.get("name"),
            "archived": bool(payload.get("archived")),
            "pushed_at": payload.get("pushed_at"),
            "default_branch_api": payload.get("default_branch"),
            "repository_size_kb": payload.get("size"),
        }
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return {"metadata_provider": "github-api-unavailable", "license_spdx_id": None, "license_name": None, "archived": None, "pushed_at": None}


def metadata_member_priority(member: tarfile.TarInfo) -> tuple[int, int, str]:
    """Prefer root notices and dependency manifests over deep vendored metadata."""
    if not member.isfile():
        return (99, 0, member.name)
    parts = PurePosixPath(member.name).parts
    if len(parts) < 2:
        return (99, 0, member.name)
    relative = PurePosixPath(*parts[1:])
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
) -> tuple[dict[str, list[str]], dict[str, int | bool]]:
    extracted = {"license": [], "manifest": [], "readme": []}
    candidates = {"license": 0, "manifest": 0, "readme": 0}
    count = 0
    scanned = 0
    uncompressed_bytes = 0
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive_path, "r:") as archive:
        members = archive.getmembers()
        for member in members:
            scanned += 1
            uncompressed_bytes += max(0, member.size)
            if scanned > MAX_SCANNED_MEMBERS:
                raise ValueError("archive exceeds metadata member scan limit")
            if uncompressed_bytes > MAX_UNCOMPRESSED_BYTES:
                raise ValueError("archive exceeds metadata decompression scan limit")
            if not member.isfile() or member.size > MAX_METADATA_FILE:
                continue
            parts = PurePosixPath(member.name).parts
            if len(parts) < 2 or PurePosixPath(member.name).is_absolute() or ".." in parts or "\\" in member.name:
                continue
            relative = PurePosixPath(*parts[1:])
            kind = metadata_kind(relative)
            if kind:
                candidates[kind] += 1
        members.sort(key=metadata_member_priority)
        for member in members:
            if not member.isfile() or member.size > MAX_METADATA_FILE:
                continue
            parts = PurePosixPath(member.name).parts
            if len(parts) < 2 or PurePosixPath(member.name).is_absolute() or ".." in parts or "\\" in member.name:
                continue
            relative = PurePosixPath(*parts[1:])
            kind = metadata_kind(relative)
            if not kind:
                continue
            if kind == "license" and len(extracted["license"]) >= MAX_LICENSE_FILES:
                continue
            if kind != "license" and count >= MAX_METADATA_FILES:
                continue
            source = archive.extractfile(member)
            if source is None:
                continue
            target = destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read(MAX_METADATA_FILE + 1))
            extracted[kind].append(relative.as_posix())
            count += 1
    for values in extracted.values():
        values.sort()
    stats: dict[str, int | bool] = {
        "metadata_file_count": sum(len(values) for values in extracted.values()),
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
    }
    return extracted, stats


def validate_package_subpath(subpath: str | None) -> str | None:
    if not subpath:
        return None
    path = PurePosixPath(subpath)
    windows = PureWindowsPath(subpath)
    if path.is_absolute() or windows.drive or "\\" in subpath or ".." in path.parts or ".." in windows.parts:
        raise ValueError(f"unsafe package subpath: {subpath}")
    return path.as_posix()


def acquire_repository(
    remote_url: str, output: Path, token: str | None, entries: list[dict[str, Any]]
) -> dict[str, Any]:
    key = hashlib.sha256(remote_url.encode("utf-8")).hexdigest()[:16]
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", remote_url.rstrip("/").split("/")[-1].removesuffix(".git"))[:60] or "source"
    archive_path = output / "sources" / f"{slug}-{key}.tar"
    metadata_path = output / "metadata" / f"{slug}-{key}"
    archive_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="glafira-tauri-source-") as temp:
        work = Path(temp)
        git_dir = work / "repo"
        git_dir.mkdir()
        env = os.environ.copy()
        env.update({
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ALLOW_PROTOCOL": "https",
            "GIT_OPTIONAL_LOCKS": "0",
        })
        _run_git(["init", "--quiet"], git_dir, env)
        _run_git(["remote", "add", "origin", remote_url], git_dir, env)
        symref = _run_git(["ls-remote", "--symref", "origin", "HEAD"], git_dir, env)
        default_branch, advertised_sha = parse_default_head(symref)
        _run_git(["fetch", "--depth=1", "--no-tags", "origin", f"refs/heads/{default_branch}"], git_dir, env)
        commit_sha = _run_git(["rev-parse", "FETCH_HEAD^{commit}"], git_dir, env).strip().lower()
        if commit_sha != advertised_sha:
            # The branch may have moved between ls-remote and fetch. Pin the
            # advertised commit explicitly; fail rather than silently drift.
            _run_git(["fetch", "--depth=1", "--no-tags", "origin", advertised_sha], git_dir, env)
            commit_sha = _run_git(["rev-parse", "FETCH_HEAD^{commit}"], git_dir, env).strip().lower()
            if commit_sha != advertised_sha:
                raise RuntimeError("default branch moved during acquisition; exact advertised commit could not be fetched")

        verified_subpaths: list[str] = []
        for entry in entries:
            subpath = validate_package_subpath(entry.get("parsed_package_subpath"))
            if subpath:
                object_spec = f"{commit_sha}:{subpath}"
                _run_git(["cat-file", "-e", object_spec], git_dir, env)
                object_type = _run_git(["cat-file", "-t", object_spec], git_dir, env).strip()
                if object_type not in {"tree", "blob"}:
                    raise RuntimeError(f"package_subpath does not resolve to a tree/blob at pinned commit: {subpath}")
                verified_subpaths.append(subpath)

        # git archive applies export-ignore/export-subst from tracked .gitattributes.
        # Refuse such trees rather than recording a digest for a non-exact snapshot.
        tracked_paths = _run_git(["ls-tree", "-r", "--name-only", commit_sha], git_dir, env).splitlines()
        for tracked_path in tracked_paths:
            if PurePosixPath(tracked_path).name == ".gitattributes":
                attributes = _run_git(["show", f"{commit_sha}:{tracked_path}"], git_dir, env)
                if re.search(r"(?m)^\s*[^#\n]*\bexport-(?:ignore|subst)\b", attributes):
                    raise RuntimeError(
                        f"refusing non-exact git archive: {tracked_path} contains export-ignore/export-subst"
                    )

        try:
            with archive_path.open("wb") as target:
                proc = subprocess.Popen(
                    ["git", "archive", "--format=tar", "--prefix=repository/", commit_sha],
                    cwd=git_dir, env=env, stdout=target, stderr=subprocess.DEVNULL,
                )
                deadline = time.monotonic() + COMMAND_TIMEOUT_SECONDS
                while proc.poll() is None:
                    if archive_path.stat().st_size > MAX_ARCHIVE_BYTES:
                        proc.kill()
                        proc.wait()
                        raise RuntimeError(f"archive exceeds {MAX_ARCHIVE_BYTES} byte safety cap")
                    if time.monotonic() >= deadline:
                        proc.kill()
                        proc.wait()
                        raise TimeoutError("git archive exceeded command timeout")
                    time.sleep(0.1)
                if proc.returncode != 0:
                    raise RuntimeError(f"git archive failed with exit code {proc.returncode}")
            total = archive_path.stat().st_size
            if total > MAX_ARCHIVE_BYTES:
                raise RuntimeError(f"archive exceeds {MAX_ARCHIVE_BYTES} byte safety cap")
            digest = hashlib.sha256()
            with archive_path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
        except Exception:
            archive_path.unlink(missing_ok=True)
            raise

    metadata = github_metadata(remote_url, token)
    extracted, metadata_stats = extract_metadata(archive_path, metadata_path)
    spdx_id = metadata.get("license_spdx_id")
    license_state = (
        "spdx_reported_unreviewed"
        if isinstance(spdx_id, str) and spdx_id.strip() and spdx_id.upper() != "NOASSERTION"
        else "license_file_present_unreviewed" if extracted["license"] else "UNKNOWN"
    )
    return {
        "repository_url": remote_url.removesuffix(".git"),
        "default_branch": default_branch,
        "commit_sha": commit_sha,
        "archive_file": str(archive_path.relative_to(output)),
        "archive_size_bytes": total,
        "archive_sha256": digest.hexdigest(),
        **metadata,
        "extracted_license_files": extracted["license"],
        "extracted_manifest_files": extracted["manifest"],
        "extracted_readme_files": extracted["readme"],
        **metadata_stats,
        "license_status": license_state,
        "verified_package_subpaths": sorted(set(verified_subpaths)),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")
    proxy_url = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if os.environ.get("GLAFIRA_REQUIRE_APPROVED_PROXY") == "1" and not proxy_url:
        raise SystemExit("GLAFIRA_APPROVED_HTTPS_PROXY is required for this task")
    if proxy_url:
        validate_proxy_url(proxy_url)
        os.environ["HTTPS_PROXY"] = proxy_url
        os.environ["https_proxy"] = proxy_url
        os.environ["NO_PROXY"] = ""
        os.environ["no_proxy"] = ""
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    entries = catalog.get("entries", [])
    expected_entries = int(catalog.get("entry_count", 0))
    if expected_entries < 1 or len(entries) != expected_entries:
        raise SystemExit(f"catalog entry_count mismatch: expected {expected_entries}, found {len(entries)}")
    expected_repositories = int(catalog.get("unique_repository_count", 0))
    if expected_repositories < 1:
        raise SystemExit("catalog unique_repository_count must be positive")
    repositories: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        remote, subpath = canonical_repository_url(entry["source_url"])
        if remote.removesuffix(".git") != entry["repository_url"].rstrip("/"):
            raise SystemExit(f"repository URL mismatch for {entry['name']}")
        entry["canonical_remote"] = remote
        entry["parsed_package_subpath"] = subpath
        repositories.setdefault(remote, []).append(entry)
    if len(repositories) != expected_repositories:
        raise SystemExit(f"catalog unique_repository_count mismatch: expected {expected_repositories}, found {len(repositories)}")
    args.output.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 4))) as pool:
        futures = {
            pool.submit(acquire_repository, remote, args.output, token, repositories[remote]): remote
            for remote in repositories
        }
        for future in concurrent.futures.as_completed(futures):
            remote = futures[future]
            try:
                result = future.result()
                result["entries"] = [
                    {
                        "name": e["name"],
                        "source_url": e["source_url"],
                        "package_subpath": e["parsed_package_subpath"],
                        "package_subpath_verified": (
                            not e["parsed_package_subpath"]
                            or validate_package_subpath(e["parsed_package_subpath"]) in result["verified_package_subpaths"]
                        ),
                        "version_marker": e["version_marker"],
                    }
                    for e in sorted(repositories[remote], key=lambda x: x["name"])
                ]
                results.append(result)
                print(f"DOWNLOADED {remote}@{result['commit_sha'][:12]} {result['archive_size_bytes']} bytes {result['archive_sha256']}")
            except Exception as error:
                errors.append(f"{remote}: {error}")
                print(f"FAILED {remote}: {error}")
    results.sort(key=lambda item: item["repository_url"])
    inventory = {
        "schema_version": 1,
        "source_catalog": catalog.get("source_catalog"),
        "source_catalog_commit": catalog.get("source_catalog_commit"),
        "catalog_entry_count": len(entries),
        "unique_repository_count": len(repositories),
        "downloaded_repository_count": len(results),
        "failed_repository_count": len(errors),
        "repositories": results,
        "errors": sorted(errors),
        "license_policy": "UNKNOWN means no SPDX metadata or extracted license file was found; no license is inferred.",
    }
    inventory_path = args.output / "inventory.json"
    inventory_path.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if errors:
        raise SystemExit(f"{len(errors)} repository downloads failed; see inventory.json")
    if len(results) != len(repositories):
        raise SystemExit("downloaded repository count does not match deduplicated catalog")
    print(f"PASS: {len(entries)} entries, {len(repositories)} unique repositories, {len(results)} downloads")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
