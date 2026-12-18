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
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import BinaryIO

MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
MAX_API_BYTES = 2 * 1024 * 1024
MAX_METADATA_FILE_BYTES = 1024 * 1024
MAX_METADATA_FILES = 400
MAX_LICENSE_FILES = 200
MAX_ZIP_ENTRIES = 100000
MAX_ZIP_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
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

class SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects that could forward an authenticated request off-origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        old_origin = (old.scheme.lower(), (old.hostname or "").lower(), old.port or 443)
        new_origin = (new.scheme.lower(), (new.hostname or "").lower(), new.port or 443)
        if old_origin != new_origin:
            raise urllib.error.HTTPError(
                newurl, code, "cross-origin redirect rejected", headers, fp
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def validate_proxy_url(proxy_url: str) -> str:
    parsed = urllib.parse.urlsplit(proxy_url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("approved proxy URL must include a valid explicit port") from exc
    if (
        parsed.scheme != "http" or not parsed.hostname or port is None
        or parsed.path not in ("", "/")
        or parsed.username or parsed.password or parsed.query or parsed.fragment
    ):
        raise ValueError(
            "urllib requires an owner-approved http:// CONNECT proxy without embedded credentials; "
            "TLS-to-proxy URLs are not supported by this transport"
        )
    return proxy_url


def request_bytes(url: str, limit: int, token: str | None = None) -> bytes:
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in {"api.github.com", "codeload.github.com"}:
        raise ValueError("source URL must use an approved GitHub HTTPS origin")
    headers = {"User-Agent": USER_AGENT}
    if host == "api.github.com":
        headers["Accept"] = "application/vnd.github+json"
    if token and host == "api.github.com":
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)

    proxy_url = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if not proxy_url:
        raise RuntimeError("GLAFIRA_APPROVED_HTTPS_PROXY is required")
    validate_proxy_url(proxy_url)
    # urllib's ProxyHandler honors ambient NO_PROXY/no_proxy. Clear both so
    # approved_proxy_only cannot silently fall back to direct egress.
    os.environ["NO_PROXY"] = ""
    os.environ["no_proxy"] = ""
    handlers = [
        urllib.request.ProxyHandler({"https": proxy_url}),
        SameOriginRedirectHandler(),
    ]
    opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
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
            posix_parts = PurePosixPath(path).parts
            windows_path = PureWindowsPath(path)
            if (
                not path
                or path.startswith(("/", "\\"))
                or "\\" in path
                or windows_path.drive
                or ".." in posix_parts
                or ".." in windows_path.parts
            ):
                raise ValueError("unsafe archive path detected")
            parts = posix_parts
            basename = parts[-1].lower() if parts else ""
            if basename.startswith(("license", "copying", "notice")):
                found.append(path)
    return sorted(set(found))


METADATA_MANIFEST_NAMES = {
    "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json",
    "pnpm-lock.yaml", "yarn.lock", "pyproject.toml", "requirements.txt",
    "go.mod", "go.sum", "Makefile", "CMakeLists.txt", "build.gradle",
    "build.gradle.kts", "gradle.lockfile", "verification-metadata.xml",
    "libs.versions.toml", "Pipfile.lock", "poetry.lock", "uv.lock",
}
METADATA_README_NAMES = {"README", "README.md", "README.rst", "README.txt"}


def safe_metadata_path(name: str) -> PurePosixPath | None:
    posix = PurePosixPath(name)
    windows = PureWindowsPath(name)
    parts = posix.parts
    windows_parts = windows.parts
    unsafe_windows_component = any(
        PureWindowsPath(part).drive or PureWindowsPath(part).root
        for part in windows_parts
    )
    contains_windows_separator = any(ord(character) == 92 for character in name)
    if (
        len(parts) < 2 or posix.is_absolute() or windows.drive
        or contains_windows_separator or unsafe_windows_component
        or ".." in parts or ".." in windows_parts
    ):
        return None
    return PurePosixPath(*parts[1:])


def metadata_kind(path: PurePosixPath) -> str | None:
    upper = path.name.upper()
    if any(
        upper == prefix or upper.startswith(prefix + ".")
        or upper.startswith(prefix + "_") or upper.startswith(prefix + "-")
        for prefix in ("LICENSE", "LICENCE", "COPYING", "NOTICE", "PATENTS")
    ):
        return "license"
    if path.name in METADATA_MANIFEST_NAMES:
        return "manifest"
    if path.name in METADATA_README_NAMES:
        return "readme"
    return None


def metadata_member_priority(info: zipfile.ZipInfo) -> tuple[int, int, str]:
    relative = safe_metadata_path(info.filename)
    if relative is None:
        return (99, 0, info.filename)
    kind = metadata_kind(relative)
    if kind is None:
        return (99, 0, info.filename)
    depth = len(relative.parts)
    if kind == "license":
        priority = 0 if depth == 1 else 3 if depth == 2 else 5
    elif kind == "manifest":
        priority = 1 if depth == 1 else 2 if depth == 2 else 4
    else:
        priority = 6
    return (priority, depth, info.filename)


def extract_metadata(
    archive_bytes: bytes, destination: Path
) -> tuple[dict[str, list[str]], dict[str, object]]:
    found = {"license": [], "manifest": [], "readme": []}
    candidates = {"license": 0, "manifest": 0, "readme": 0}
    digests: list[dict[str, object]] = []
    other_count = 0
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as bundle:
        infos = bundle.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValueError("source archive exceeds ZIP entry-count limit")
        uncompressed = sum(max(0, info.file_size) for info in infos)
        if uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
            raise ValueError("source archive exceeds uncompressed-size limit")
        for info in infos:
            if info.is_dir() or info.file_size > MAX_METADATA_FILE_BYTES:
                continue
            relative = safe_metadata_path(info.filename)
            if relative is None:
                continue
            kind = metadata_kind(relative)
            if kind:
                candidates[kind] += 1
        infos.sort(key=metadata_member_priority)
        destination.mkdir(parents=True, exist_ok=True)
        for info in infos:
            if info.is_dir() or info.file_size > MAX_METADATA_FILE_BYTES:
                continue
            relative = safe_metadata_path(info.filename)
            if relative is None:
                continue
            kind = metadata_kind(relative)
            if kind is None:
                continue
            if kind == "license" and len(found["license"]) >= MAX_LICENSE_FILES:
                continue
            if kind != "license" and other_count >= MAX_METADATA_FILES:
                continue
            raw = bundle.read(info)
            destination_root = destination.resolve()
            target = destination_root.joinpath(*relative.parts)
            resolved_target = target.resolve()
            if not resolved_target.is_relative_to(destination_root):
                raise ValueError("metadata extraction path escapes destination")
            resolved_target.parent.mkdir(parents=True, exist_ok=True)
            resolved_target.write_bytes(raw)
            found[kind].append(relative.as_posix())
            digests.append({
                "path": relative.as_posix(),
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
            if kind != "license":
                other_count += 1
        corrupt = bundle.testzip()
        if corrupt is not None:
            raise ValueError("source archive CRC failure: " + corrupt)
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
    extracted, metadata_stats = extract_metadata(archive, output_dir / "metadata" / slug)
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
        "extracted_license_files": extracted["license"],
        "extracted_manifest_files": extracted["manifest"],
        "extracted_readme_files": extracted["readme"],
        **metadata_stats,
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
        "execution_policy": "source acquisition plus bounded LICENSE/NOTICE and build metadata extraction only; no build, install or execution",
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
