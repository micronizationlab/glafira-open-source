#!/usr/bin/env python3
"""Acquire bounded AndroidX source JARs from Google Maven; never install or execute them."""
from __future__ import annotations

import argparse
import base64
import concurrent.futures
import hashlib
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

BASE_URL = "https://dl.google.com/dl/android/maven2"
USER_AGENT = "GLAFIRA-AndroidX-Source-JAR-Catalog/1.0"
MAX_SOURCE_JAR_BYTES = 250 * 1024 * 1024
MAX_POM_BYTES = 2 * 1024 * 1024
MAX_ZIP_ENTRIES = 20000
MAX_ZIP_UNCOMPRESSED_BYTES = 512 * 1024 * 1024
MAX_METADATA_FILE_BYTES = 2 * 1024 * 1024
MAX_LICENSE_FILES = 200


class SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old = urllib.parse.urlsplit(req.full_url)
        new = urllib.parse.urlsplit(newurl)
        old_origin = (old.scheme.lower(), (old.hostname or "").lower(), old.port or 443)
        new_origin = (new.scheme.lower(), (new.hostname or "").lower(), new.port or 443)
        if old_origin != new_origin:
            raise urllib.error.HTTPError(newurl, code, "cross-origin redirect rejected", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def validate_proxy_url(proxy_url: str) -> str:
    """Validate an HTTP CONNECT proxy with optional token or username/password auth."""
    pattern = r"^http://(?:(?:[^@/]+:[^@/]+|[^@/]+)@)?[^/:]+:\d+$"
    if not re.fullmatch(pattern, proxy_url):
        raise ValueError("expected http://[token@|username:password@]HOST:PORT")
    try:
        parsed = urllib.parse.urlsplit(proxy_url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("invalid owner-approved HTTP CONNECT proxy URL") from exc
    if not parsed.hostname or not port or parsed.query or parsed.fragment:
        raise ValueError("invalid owner-approved HTTP CONNECT proxy URL")
    return proxy_url


class AuthenticatedProxyHandler(urllib.request.ProxyHandler):
    """Put token-only Basic credentials on HTTPS CONNECT, not the origin request."""

    def proxy_open(self, req, proxy, type):
        parsed = urllib.parse.urlsplit(proxy)
        if parsed.username and parsed.password is None:
            token = urllib.parse.unquote(parsed.username)
            encoded = base64.b64encode((token + ":").encode("utf-8")).decode("ascii")
            req.add_unredirected_header("Proxy-authorization", "Basic " + encoded)
        return super().proxy_open(req, proxy, type)


def build_opener() -> urllib.request.OpenerDirector:
    proxy = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if os.environ.get("GLAFIRA_REQUIRE_APPROVED_PROXY") == "1" and not proxy:
        raise RuntimeError("GLAFIRA_APPROVED_HTTPS_PROXY is required")
    handlers: list[Any] = [SameOriginRedirectHandler()]
    if proxy:
        validate_proxy_url(proxy)
        os.environ["HTTPS_PROXY"] = proxy
        os.environ["https_proxy"] = proxy
        os.environ["NO_PROXY"] = ""
        os.environ["no_proxy"] = ""
        handlers.insert(0, AuthenticatedProxyHandler({"https": proxy}))
    return urllib.request.build_opener(*handlers)


def validate_coordinate(group: str, artifact: str, version: str) -> tuple[str, str, str]:
    pattern = re.compile(r"^[A-Za-z0-9_.-]+$")
    if not all(pattern.fullmatch(value) for value in (group, artifact, version)):
        raise ValueError("invalid Maven coordinate")
    if any(part in {"", ".", ".."} for part in group.split(".")):
        raise ValueError("invalid Maven group path")
    if artifact in {".", ".."} or version in {".", ".."} or version.startswith(".") or ".." in version:
        raise ValueError("invalid Maven artifact or version")
    return group, artifact, version


def artifact_urls(group: str, artifact: str, version: str) -> tuple[str, str]:
    group, artifact, version = validate_coordinate(group, artifact, version)
    group_path = group.replace(".", "/")
    base = f"{BASE_URL}/{group_path}/{artifact}/{version}/{artifact}-{version}"
    return base + "-sources.jar", base + ".pom"


def safe_zip_path(name: str) -> PurePosixPath | None:
    if not isinstance(name, str) or not name or "\x00" in name:
        return None
    trimmed = name.rstrip("/")
    raw_parts = trimmed.split("/")
    posix = PurePosixPath(trimmed)
    windows = PureWindowsPath(trimmed)
    reserved = {"CON", "PRN", "AUX", "NUL"} | {
        f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
    }
    if (
        not trimmed
        or name.startswith(("/", "\\"))
        or posix.is_absolute()
        or windows.drive
        or "\\" in name
        or any(part in {"", ".", ".."} for part in raw_parts)
        or any(":" in part or part.endswith((".", " ")) for part in raw_parts)
        or any(part.split(".", 1)[0].upper() in reserved for part in raw_parts)
    ):
        return None
    return PurePosixPath(*raw_parts)


def pom_licenses(payload: bytes) -> list[dict[str, str]]:
    root = ET.fromstring(payload)
    found: list[dict[str, str]] = []
    for license_node in root.findall(".//{*}licenses/{*}license"):
        name = license_node.findtext("{*}name") or ""
        url = license_node.findtext("{*}url") or ""
        distribution = license_node.findtext("{*}distribution") or ""
        found.append({"name": name.strip(), "url": url.strip(), "distribution": distribution.strip()})
    return found


def inspect_source_jar(path: Path, destination: Path | None = None) -> dict[str, Any]:
    candidates: list[zipfile.ZipInfo] = []
    license_candidate_count = 0
    oversized_license_count = 0
    entry_count = 0
    uncompressed = 0
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValueError("source JAR exceeds ZIP entry-count limit")
        raw_names: set[str] = set()
        normalized_paths: set[str] = set()
        for info in infos:
            entry_count += 1
            uncompressed += max(0, info.file_size)
            if uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise ValueError("source JAR exceeds uncompressed-size limit")
            if info.filename in raw_names:
                raise ValueError(f"source JAR contains duplicate ZIP entry: {info.filename}")
            raw_names.add(info.filename)
            safe = safe_zip_path(info.filename)
            if safe is None:
                raise ValueError(f"source JAR contains an unsafe ZIP path: {info.filename}")
            normalized = unicodedata.normalize("NFKC", safe.as_posix()).casefold()
            if normalized in normalized_paths:
                raise ValueError(f"source JAR contains colliding normalized ZIP paths: {info.filename}")
            normalized_paths.add(normalized)
        corrupt = archive.testzip()
        if corrupt is not None:
            raise ValueError(f"source JAR CRC failure: {corrupt}")
        for info in infos:
            safe = safe_zip_path(info.filename)
            if safe is None or info.is_dir():
                continue
            upper = safe.name.upper()
            is_license = any(
                upper == prefix or upper.startswith(prefix + ".")
                or upper.startswith(prefix + "_") or upper.startswith(prefix + "-")
                for prefix in ("LICENSE", "LICENCE", "COPYING", "NOTICE", "PATENTS")
            )
            if not is_license:
                continue
            license_candidate_count += 1
            if info.file_size > MAX_METADATA_FILE_BYTES:
                oversized_license_count += 1
                continue
            candidates.append(info)
        candidates.sort(key=lambda info: (len(safe_zip_path(info.filename).parts), info.filename))
        selected = candidates[:MAX_LICENSE_FILES]
        licenses: list[str] = []
        digests: list[dict[str, Any]] = []
        if destination is not None:
            destination.mkdir(parents=True, exist_ok=True)
        for info in selected:
            safe = safe_zip_path(info.filename)
            if safe is None:
                continue
            raw = archive.read(info)
            licenses.append(safe.as_posix())
            digests.append({
                "path": safe.as_posix(),
                "size_bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
            if destination is not None:
                target = destination.joinpath(*safe.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
    return {
        "zip_entries": entry_count,
        "zip_uncompressed_bytes": uncompressed,
        "license_files": sorted(licenses),
        "license_file_digests": sorted(digests, key=lambda item: item["path"]),
        "license_candidate_count": license_candidate_count,
        "license_oversize_count": oversized_license_count,
        "license_file_limit": MAX_LICENSE_FILES,
        "license_truncated": (
            license_candidate_count > MAX_LICENSE_FILES or oversized_license_count > 0
        ),
        "metadata_file_count": len(licenses),
    }

def download(url: str, destination: Path, limit: int) -> tuple[int, str]:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "dl.google.com" or not url.startswith(BASE_URL + "/"):
        raise ValueError("download URL is outside the exact Google Maven origin")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".curl-part")
    temporary.unlink(missing_ok=True)
    command = [
        "curl", "-sSfL",
        "--max-redirs", "5",
        "--proto", "=https",
        "--proto-redir", "=https",
        "--max-filesize", str(limit),
        "--header", f"User-Agent: {USER_AGENT}",
        "--output", str(temporary),
        "--write-out", "\\n%{url_effective}",
    ]
    proxy = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if proxy:
        validate_proxy_url(proxy)
        command[1:1] = ["--proxy", proxy]
    command.append(url)
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
        if result.returncode != 0:
            detail = result.stderr.replace(proxy, "[redacted proxy]") if proxy else result.stderr
            raise RuntimeError(f"curl failed (exit {result.returncode}): {detail.strip()}")
        effective_url = result.stdout.rsplit("\\n", 1)[-1].strip()
        effective = urllib.parse.urlsplit(effective_url)
        if (
            effective.scheme != "https"
            or effective.hostname != parsed.hostname
            or (effective.port or 443) != (parsed.port or 443)
        ):
            raise ValueError("cross-origin download redirect rejected")
        total = temporary.stat().st_size
        if total > limit:
            raise ValueError("download exceeds configured size limit")
        digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
        os.replace(temporary, destination)
        return total, digest
    except Exception:
        temporary.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise

def coordinate_slug(group: str, artifact: str, version: str) -> str:
    coordinate = f"{group}:{artifact}:{version}"
    readable = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{group}_{artifact}_{version}").strip("_")
    suffix = hashlib.sha256(coordinate.encode("utf-8")).hexdigest()[:12]
    return f"{readable}-{suffix}"


def expected_source_checksums(path: Path) -> dict[tuple[str, str, str], str]:
    root = ET.parse(path).getroot()
    checksums: dict[tuple[str, str, str], str] = {}
    for component in root.findall(".//{*}component"):
        group = component.attrib.get("group", "")
        artifact = component.attrib.get("name", "")
        version = component.attrib.get("version", "")
        expected_name = f"{artifact}-{version}-sources.jar"
        for item in component.findall("{*}artifact"):
            if item.attrib.get("name") != expected_name:
                continue
            checksum = item.find("{*}sha256")
            if checksum is None or not re.fullmatch(r"[0-9a-f]{64}", checksum.attrib.get("value", "")):
                raise ValueError(f"missing valid committed SHA-256 for {group}:{artifact}:{version}:sources@jar")
            checksums[(group, artifact, version)] = checksum.attrib["value"]
    return checksums


def acquire_one(
    item: dict[str, Any], output: Path, checksums: dict[tuple[str, str, str], str]
) -> dict[str, Any]:
    group, artifact, version = validate_coordinate(item["group"], item["artifact"], item["version"])
    source_url, pom_url = artifact_urls(group, artifact, version)
    slug = coordinate_slug(group, artifact, version)
    source_path = output / "sources" / f"{slug}-sources.jar"
    pom_path = output / "poms" / f"{slug}.pom"
    source_size, source_sha = download(source_url, source_path, MAX_SOURCE_JAR_BYTES)
    expected_sha = checksums.get((group, artifact, version))
    if expected_sha is None:
        raise ValueError(f"no committed Gradle verification SHA-256 for {group}:{artifact}:{version}:sources@jar")
    if source_sha != expected_sha:
        raise ValueError(f"source JAR SHA-256 mismatch for {group}:{artifact}:{version}:sources@jar")
    pom_size, pom_sha = download(pom_url, pom_path, MAX_POM_BYTES)
    source_info = inspect_source_jar(source_path, output / "metadata" / slug)
    licenses = pom_licenses(pom_path.read_bytes())
    return {
        "group": group, "artifact": artifact, "version": version,
        "family": item.get("family"), "purpose": item.get("purpose"),
        "source_url": source_url, "source_size_bytes": source_size, "source_sha256": source_sha,
        "pom_url": pom_url, "pom_size_bytes": pom_size, "pom_sha256": pom_sha,
        "pom_licenses": licenses,
        "license_status": "pom_license_reported_unreviewed" if licenses else ("source_license_file_present_unreviewed" if source_info["license_files"] else "UNKNOWN"),
        **source_info,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--verification-metadata", type=Path, required=True)
    args = parser.parse_args()
    proxy = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if os.environ.get("GLAFIRA_REQUIRE_APPROVED_PROXY") == "1" and not proxy:
        raise SystemExit("GLAFIRA_APPROVED_HTTPS_PROXY is required")
    if proxy:
        validate_proxy_url(proxy)
        os.environ["HTTPS_PROXY"] = proxy
        os.environ["https_proxy"] = proxy
        os.environ["NO_PROXY"] = ""
        os.environ["no_proxy"] = ""
    checksums = expected_source_checksums(args.verification_metadata)
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    items = catalog.get("artifacts", [])
    if len(items) != 15:
        raise SystemExit(f"catalog must contain exactly 15 artifacts; found {len(items)}")
    coordinates = [(x["group"].lower(), x["artifact"].lower(), x["version"]) for x in items]
    if len(set(coordinates)) != len(coordinates):
        raise SystemExit("catalog contains duplicate Maven coordinates")
    slugs = [coordinate_slug(*coordinate) for coordinate in coordinates]
    if len(set(slugs)) != len(slugs):
        raise SystemExit("catalog contains colliding source output slugs")
    args.output.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 3))) as pool:
        futures = {pool.submit(acquire_one, item, args.output, checksums): item for item in items}
        for future in concurrent.futures.as_completed(futures):
            item = futures[future]
            try:
                results.append(future.result())
                print(f"ACQUIRED {item['group']}:{item['artifact']}:{item['version']}")
            except Exception as exc:
                errors.append(f"{item['group']}:{item['artifact']}:{item['version']}: {exc}")
                print(f"FAILED {item['group']}:{item['artifact']}:{item['version']}: {exc}")
    results.sort(key=lambda x: (x["group"], x["artifact"], x["version"]))
    inventory = {
        "schema_version": 1,
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "catalog_artifact_count": len(items),
        "downloaded_count": len(results),
        "failed_count": len(errors),
        "artifacts": results,
        "errors": sorted(errors),
        "license_policy": "POM license declarations and source license paths are unreviewed evidence, not approval.",
    }
    (args.output / "inventory.json").write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if errors:
        raise SystemExit(f"{len(errors)} AndroidX source acquisitions failed; see inventory.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
