#!/usr/bin/env python3
"""Acquire bounded Windows-native source snapshots; never build or execute them."""
from __future__ import annotations

import argparse
import base64
import concurrent.futures
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

USER_AGENT = "GLAFIRA-Windows-Native-Source-Catalog/1.0"
MAX_ARCHIVE_BYTES = 2 * 1024 * 1024 * 1024
MAX_API_BYTES = 2 * 1024 * 1024
MAX_METADATA_FILE_BYTES = 2 * 1024 * 1024
MAX_METADATA_FILES = 400
MAX_LICENSE_FILES = 200
MAX_SCANNED_MEMBERS = 100000
MAX_UNCOMPRESSED_BYTES = 4 * 1024 * 1024 * 1024
MAX_SOURCE_FILES = 10000
MAX_SOURCE_FILE_BYTES = 4 * 1024 * 1024
MAX_SOURCE_SCAN_BYTES = 256 * 1024 * 1024
MAX_SOURCE_PATHS_PER_CAPABILITY = 50
LICENSE_PREFIXES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "PATENTS")
MANIFEST_NAMES = {
    "Cargo.toml", "Cargo.lock", "package.json", "package-lock.json",
    "pyproject.toml", "requirements.txt", "go.mod", "go.sum",
    "Directory.Build.props", "Directory.Packages.props", "global.json",
    "CMakeLists.txt", "Makefile", "packages.lock.json", "NuGet.Config",
    "Directory.Build.targets", "CMakePresets.json", "global.json",
}

SOURCE_SUFFIXES = {
    ".c", ".cc", ".cpp", ".h", ".hpp", ".idl", ".rs", ".cs",
    ".json", ".xml", ".props", ".targets", ".toml", ".def",
    ".manifest", ".csproj", ".vcxproj",
}
CAPABILITY_SYMBOLS = {
    "dpapi": ("CryptProtectData", "CryptUnprotectData", "CryptProtectMemory", "CryptUnprotectMemory"),
    "credential-manager": ("CredWriteW", "CredReadW", "CredDeleteW", "CredEnumerateW"),
    "cng": ("BCryptGenRandom", "BCryptOpenAlgorithmProvider", "NCryptProtectSecret", "NCryptUnprotectSecret", "NCryptCreatePersistedKey"),
    "job-objects": ("CreateJobObjectW", "SetInformationJobObject", "AssignProcessToJobObject", "TerminateJobObject", "JOBOBJECT_EXTENDED_LIMIT_INFORMATION"),
    "notifications": ("AppNotificationManager", "ToastNotification", "ToastNotificationManager", "CreateToastNotifier", "Windows.UI.Notifications"),
    "autostart": ("StartupTask", "IStartupTask", "Windows.ApplicationModel.StartupTask", "RunOnce"),
    "window-state": ("GetWindowPlacement", "SetWindowPlacement", "SetWindowPos", "MonitorFromWindow", "GetDpiForWindow", "AppWindow"),
    "file-pickers": ("FileOpenPicker", "FileSavePicker", "IFileOpenDialog", "IFileSaveDialog", "GetOpenFileNameW", "IStorageFile"),
    "webview2": ("ICoreWebView2", "CoreWebView2", "WebView2Loader.dll"),
    "service-management": ("CreateServiceW", "StartServiceW", "OpenSCManagerW", "RegisterServiceCtrlHandlerExW"),
    "device-ble-usb": (
        "BluetoothLEAdvertisementWatcher", "BluetoothLEDevice", "GattDeviceService",
        "GattCharacteristic", "SerialDevice", "DeviceInformation",
        "Windows.Devices.Bluetooth", "Windows.Devices.SerialCommunication",
        "Windows.Devices.Usb", "UsbDevice", "WinUsb_Initialize", "WinUsb_ReadPipe",
        "WinUsb_WritePipe", "WinUsb_QueryPipe", "SetupDiGetClassDevsW",
        "SetupDiEnumDeviceInterfaces", "SetupDiGetDeviceInterfaceDetailW",
        "HidD_GetAttributes", "HidD_GetFeature", "HidD_SetFeature",
    ),
    "tls-certificates": ("AcquireCredentialsHandle", "CertGetCertificateChain", "CertVerifyCertificateChainPolicy", "SCHANNEL_CRED", "WinHttpOpen", "InternetOpenW"),
    "com-winrt": ("RoInitialize", "CoInitializeEx", "Windows::Foundation"),
}


CAPABILITY_PATTERNS = {
    capability: tuple(
        (symbol, re.compile(rf"(?<![A-Za-z0-9_]){re.escape(symbol)}(?![A-Za-z0-9_])", re.IGNORECASE))
        for symbol in symbols
    )
    for capability, symbols in CAPABILITY_SYMBOLS.items()
}


def decode_source_text(payload: bytes) -> str | None:
    """Decode text source files without silently dropping UTF-16 Windows source."""
    for encoding in ("utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "cp1252"):
        try:
            decoded = payload.decode(encoding, errors="strict")
        except UnicodeDecodeError:
            continue
        if encoding == "cp1252" and any(
            (ord(character) < 32 and character not in "\t\n\r\f")
            or 0x7F <= ord(character) <= 0x9F
            for character in decoded
        ):
            continue
        return decoded
    return None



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
    """Use direct HTTPS only for the fixed public source allowlist and immutable pins."""
    if os.environ.get("GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES") == "1":
        if os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY"):
            raise RuntimeError("direct pinned-source mode and proxy mode are mutually exclusive")
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            SameOriginRedirectHandler(),
        )
    proxy = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if not proxy:
        raise RuntimeError(
            "GLAFIRA_APPROVED_HTTPS_PROXY is required unless direct public pinned-source mode is enabled"
        )
    validate_proxy_url(proxy)
    os.environ["NO_PROXY"] = ""
    os.environ["no_proxy"] = ""
    handlers: list[Any] = [
        AuthenticatedProxyHandler({"https": proxy}),
        SameOriginRedirectHandler(),
    ]
    return urllib.request.build_opener(*handlers)


def request_json(url: str, token: str) -> dict[str, Any]:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "api.github.com":
        raise ValueError("GitHub API request must use the exact HTTPS api.github.com origin")
    command = [
        "curl", "-sSfL", "--max-redirs", "5",
        "--proto", "=https", "--proto-redir", "=https",
        "--max-filesize", str(MAX_API_BYTES),
        "--header", "Accept: application/vnd.github+json",
        "--header", f"User-Agent: {USER_AGENT}",
        "--write-out", "\\n%{url_effective}",
    ]
    if token and os.environ.get("GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES") != "1":
        command.extend(["--header", "Authorization: Bearer " + token])
    proxy = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
    if proxy:
        validate_proxy_url(proxy)
        command[1:1] = ["--proxy", proxy]
    command.append(url)
    result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    if result.returncode != 0:
        detail = result.stderr.replace(proxy, "[redacted proxy]") if proxy else result.stderr
        raise RuntimeError(f"curl GitHub API request failed (exit {result.returncode}): {detail.strip()}")
    try:
        payload_text, effective_url = result.stdout.rsplit("\\n", 1)
    except ValueError as error:
        raise RuntimeError("curl did not report the effective GitHub API URL") from error
    effective = urllib.parse.urlsplit(effective_url.strip())
    if effective.scheme != "https" or effective.hostname != "api.github.com" or (effective.port or 443) != 443:
        raise ValueError("cross-origin GitHub API redirect rejected")
    payload = payload_text.encode("utf-8")
    if len(payload) > MAX_API_BYTES:
        raise ValueError("GitHub API response exceeds size limit")
    value = json.loads(payload.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("GitHub API response must be an object")
    return value


def safe_metadata_path(name: str) -> PurePosixPath | None:
    posix = PurePosixPath(name)
    windows = PureWindowsPath(name)
    parts = posix.parts
    windows_parts = windows.parts
    reserved = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?$", re.IGNORECASE)
    if (
        len(parts) < 2 or posix.is_absolute() or windows.is_absolute()
        or windows.drive or windows.root or "\\" in name
        or ".." in parts or ".." in windows_parts
        or any(
            ":" in part or part.endswith((" ", "."))
            or reserved.fullmatch(part) is not None
            for part in parts
        )
    ):
        return None
    return PurePosixPath(*parts[1:])


def metadata_kind(path: PurePosixPath) -> str | None:
    upper = path.name.upper()
    if any(
        upper == prefix or upper.startswith(prefix + ".")
        or upper.startswith(prefix + "_") or upper.startswith(prefix + "-")
        for prefix in LICENSE_PREFIXES
    ):
        return "license"
    if path.name in MANIFEST_NAMES or path.suffix.lower() in {".csproj", ".vcxproj", ".props", ".targets"}:
        return "manifest"
    if path.name.lower() in {"readme.md", "readme.rst", "readme.txt"} and len(path.parts) <= 2:
        return "readme"
    return None


def verify_gzip_integrity(path: Path) -> None:
    total = 0
    with gzip.open(path, "rb") as stream:
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            if total > MAX_UNCOMPRESSED_BYTES:
                raise ValueError("gzip stream exceeds decompressed-byte limit")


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
) -> tuple[dict[str, list[str]], dict[str, Any]]:
    """Scan bounded metadata and Windows API symbols; publish no source-code excerpts."""
    candidates: list[tuple[tuple[int, int, str], int, str, str, PurePosixPath, int]] = []
    counts = {"license": 0, "manifest": 0, "readme": 0}
    oversize_count = 0
    oversize_by_kind = {"license": 0, "manifest": 0, "readme": 0}
    scanned = 0
    declared_uncompressed = 0
    source_file_candidates = 0
    source_files_scanned = 0
    source_scan_bytes = 0
    source_scan_oversize_count = 0
    source_scan_undecodable_count = 0
    source_scan_rejected_path_count = 0
    source_scan_truncated = False
    capability_hits: dict[str, dict[str, Any]] = {}

    # Streaming mode prevents tarfile.getmembers() from retaining an unbounded
    # archive index. This pass also indexes API symbol names and paths only.
    with tarfile.open(archive_path, "r|gz") as archive:
        for member in archive:
            scanned += 1
            declared_uncompressed += max(0, member.size)
            if scanned > MAX_SCANNED_MEMBERS:
                raise ValueError("archive exceeds scanned-member limit")
            if declared_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise ValueError("archive exceeds decompressed-byte scan limit")
            if not member.isfile():
                continue
            relative = safe_metadata_path(member.name)
            if relative is None:
                candidate_suffix = PurePosixPath(member.name.replace("\\", "/")).suffix.lower()
                if candidate_suffix in SOURCE_SUFFIXES:
                    source_scan_rejected_path_count += 1
                    source_scan_truncated = True
                continue

            kind = metadata_kind(relative)
            if kind:
                counts[kind] += 1
                if member.size > MAX_METADATA_FILE_BYTES:
                    oversize_count += 1
                    oversize_by_kind[kind] += 1
                else:
                    candidates.append((
                        metadata_member_priority(member),
                        member.offset,
                        member.name,
                        kind,
                        relative,
                        member.size,
                    ))

            if relative.suffix.lower() not in SOURCE_SUFFIXES:
                continue
            source_file_candidates += 1
            if source_file_candidates > MAX_SOURCE_FILES:
                source_scan_truncated = True
                continue
            if member.size > MAX_SOURCE_FILE_BYTES:
                source_scan_oversize_count += 1
                source_scan_truncated = True
                continue
            if source_scan_bytes + member.size > MAX_SOURCE_SCAN_BYTES:
                source_scan_truncated = True
                continue
            source = archive.extractfile(member)
            if source is None:
                raise ValueError("selected source member could not be read")
            payload = source.read(MAX_SOURCE_FILE_BYTES + 1)
            if len(payload) > MAX_SOURCE_FILE_BYTES or len(payload) != member.size:
                raise ValueError("source member exceeds its declared bounded size")
            source_scan_bytes += len(payload)
            source_text = decode_source_text(payload)
            if source_text is None:
                source_scan_undecodable_count += 1
                source_scan_truncated = True
                continue
            source_files_scanned += 1
            for capability, patterns in CAPABILITY_PATTERNS.items():
                hits = [symbol for symbol, pattern in patterns if pattern.search(source_text)]
                if not hits:
                    continue
                record = capability_hits.setdefault(
                    capability,
                    {"symbols": set(), "paths": [], "path_count": 0, "paths_truncated": False},
                )
                record["symbols"].update(hits)
                record["path_count"] += 1
                path_value = relative.as_posix()
                if path_value not in record["paths"]:
                    if len(record["paths"]) < MAX_SOURCE_PATHS_PER_CAPABILITY:
                        record["paths"].append(path_value)
                    else:
                        record["paths_truncated"] = True

    selected: dict[int, tuple[str, PurePosixPath, int]] = {}
    license_count = 0
    other_count = 0
    for _, offset, _name, kind, relative, size in sorted(candidates):
        if kind == "license":
            if license_count >= MAX_LICENSE_FILES:
                continue
            license_count += 1
        else:
            if other_count >= MAX_METADATA_FILES:
                continue
            other_count += 1
        selected[offset] = (kind, relative, size)

    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}.tmp-", dir=destination.parent))
    backup: Path | None = None
    found = {"license": [], "manifest": [], "readme": []}
    try:
        with tarfile.open(archive_path, "r|gz") as archive:
            for member in archive:
                selected_entry = selected.get(member.offset)
                if selected_entry is None:
                    continue
                kind, relative, expected_size = selected_entry
                if not member.isfile() or member.size != expected_size:
                    raise ValueError("archive metadata changed between bounded scan and extraction")
                source = archive.extractfile(member)
                if source is None:
                    raise ValueError("selected metadata member could not be read")
                payload = source.read(MAX_METADATA_FILE_BYTES + 1)
                if len(payload) > MAX_METADATA_FILE_BYTES or len(payload) != expected_size:
                    raise ValueError("metadata member exceeds its declared bounded size")
                target = staging.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
                found[kind].append(relative.as_posix())

        for values in found.values():
            values.sort()

        if destination.exists():
            backup_holder = Path(tempfile.mkdtemp(
                prefix=f".{destination.name}.backup-", dir=destination.parent
            ))
            backup_holder.rmdir()
            backup = backup_holder
            os.replace(destination, backup)
        try:
            os.replace(staging, destination)
        except Exception:
            if backup is not None and backup.exists() and not destination.exists():
                os.replace(backup, destination)
            raise
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    source_api_index = {
        "source_file_candidates": source_file_candidates,
        "source_files_scanned": source_files_scanned,
        "source_scan_bytes": source_scan_bytes,
        "source_scan_oversize_count": source_scan_oversize_count,
        "source_scan_undecodable_count": source_scan_undecodable_count,
        "source_scan_rejected_path_count": source_scan_rejected_path_count,
        "source_scan_truncated": source_scan_truncated,
        "capabilities": {
            capability: {
                "symbols": sorted(record["symbols"]),
                "paths": sorted(record["paths"]),
                "path_count": record["path_count"],
                "paths_truncated": record["paths_truncated"],
            }
            for capability, record in sorted(capability_hits.items())
        },
    }
    stats: dict[str, Any] = {
        "metadata_file_count": sum(len(values) for values in found.values()),
        "metadata_file_limit": MAX_METADATA_FILES,
        "license_file_limit": MAX_LICENSE_FILES,
        "metadata_candidate_count": sum(counts.values()),
        "license_candidate_count": counts["license"],
        "manifest_candidate_count": counts["manifest"],
        "readme_candidate_count": counts["readme"],
        "metadata_oversize_count": oversize_count,
        "license_truncated": counts["license"] > MAX_LICENSE_FILES
            or oversize_by_kind["license"] > 0,
        "manifest_truncated": counts["manifest"] + counts["readme"] > MAX_METADATA_FILES
            or oversize_by_kind["manifest"] + oversize_by_kind["readme"] > 0,
        "metadata_truncated": (
            counts["license"] > MAX_LICENSE_FILES
            or counts["manifest"] + counts["readme"] > MAX_METADATA_FILES
            or oversize_count > 0
        ),
        "source_api_index": source_api_index,
    }
    return found, stats


def write_source_api_index(output: Path, results: list[dict[str, Any]], errors: list[str]) -> None:
    """Publish capability names and source paths only; never publish source text or archives."""
    repositories: list[dict[str, Any]] = []
    aggregate: dict[str, dict[str, Any]] = {}
    for result in sorted(results, key=lambda item: item["source_id"]):
        scan = result.get("source_api_index", {})
        repositories.append({
            "source_id": result["source_id"],
            "source_type": result["source_type"],
            "repository": result["repository"],
            "source_ref": result["source_ref"],
            "version": result.get("version"),
            "commit_sha": result.get("commit_sha"),
            "archive_sha256": result["archive_sha256"],
            "source_file_candidates": scan.get("source_file_candidates", 0),
            "source_files_scanned": scan.get("source_files_scanned", 0),
            "source_scan_bytes": scan.get("source_scan_bytes", 0),
            "source_scan_oversize_count": scan.get("source_scan_oversize_count", 0),
            "source_scan_undecodable_count": scan.get("source_scan_undecodable_count", 0),
            "source_scan_rejected_path_count": scan.get("source_scan_rejected_path_count", 0),
            "source_scan_truncated": scan.get("source_scan_truncated", True),
            "metadata_truncated": result.get("metadata_truncated", True),
            "license_truncated": result.get("license_truncated", True),
            "manifest_truncated": result.get("manifest_truncated", True),
            "capabilities": scan.get("capabilities", {}),
        })
        for capability, hit in scan.get("capabilities", {}).items():
            record = aggregate.setdefault(
                capability,
                {"source_ids": [], "symbols": set(), "paths": [], "path_count": 0, "paths_truncated": False},
            )
            record["source_ids"].append(result["source_id"])
            record["symbols"].update(hit.get("symbols", []))
            record["path_count"] += hit.get("path_count", len(hit.get("paths", [])))
            record["paths_truncated"] = (
                record["paths_truncated"] or hit.get("paths_truncated", False)
            )
            for path_value in hit.get("paths", []):
                if len(record["paths"]) < 100:
                    record["paths"].append({
                        "source_id": result["source_id"],
                        "repository": result["repository"],
                        "path": path_value,
                    })
                else:
                    record["paths_truncated"] = True

    analysis_complete = (
        not errors
        and all(
            not result.get("metadata_truncated", True)
            and result.get("source_api_index", {}).get("source_file_candidates", 0) > 0
            and result.get("source_api_index", {}).get("source_files_scanned", 0) > 0
            and not result.get("source_api_index", {}).get("source_scan_truncated", True)
            and all(
                not hit.get("paths_truncated", True)
                for hit in result.get("source_api_index", {}).get("capabilities", {}).values()
            )
            for result in results
        )
        and all(record["path_count"] <= 100 for record in aggregate.values())
    )
    report = {
        "schema_version": 1,
        "analysis_kind": "bounded_windows_api_symbol_and_path_index",
        "analysis_complete": analysis_complete,
        "source_code_excerpts_published": False,
        "source_archives_published": False,
        "catalog_source_count": len(results) + len(errors),
        "analyzed_source_count": len(results),
        "failed_source_count": len(errors),
        "scan_limits": {
            "max_archive_uncompressed_bytes": MAX_UNCOMPRESSED_BYTES,
            "max_archive_members": MAX_SCANNED_MEMBERS,
            "max_source_files": MAX_SOURCE_FILES,
            "max_source_file_bytes": MAX_SOURCE_FILE_BYTES,
            "max_source_scan_bytes_per_repository": MAX_SOURCE_SCAN_BYTES,
            "max_paths_per_capability_per_repository": MAX_SOURCE_PATHS_PER_CAPABILITY,
        },
        "repositories": repositories,
        "capabilities": [
            {
                "capability": capability,
                "source_ids": sorted(record["source_ids"]),
                "symbols": sorted(record["symbols"]),
                "paths": record["paths"],
                "path_count": record["path_count"],
                "paths_truncated": record["paths_truncated"],
            }
            for capability, record in sorted(aggregate.items())
        ],
        "errors": sorted(errors),
        "interpretation": (
            "Symbol/path matches are source-discovery evidence only. They do not prove "
            "runtime behavior, security suitability, license approval or GLAFIRA integration."
        ),
    }
    json_path = output / "source-api-index.json"
    json_temp = output / ".source-api-index.json.tmp"
    json_temp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(json_temp, json_path)

    lines = [
        "# Windows-native API source index",
        "",
        "This is a bounded symbol/path scan of ephemeral source archives. It contains no source-code excerpts or archive bytes.",
        "Matches are discovery evidence only, not proof of behavior, suitability, license approval or integration.",
        "",
        f"- Source archives analyzed: {len(results)}",
        f"- Acquisition failures: {len(errors)}",
        f"- Analysis complete: {str(analysis_complete).lower()}",
        "",
        "| Capability | Source archives with matches | Symbols |",
        "|---|---:|---|",
    ]
    for capability in report["capabilities"]:
        lines.append(
            f"| {capability['capability']} | {len(capability['source_ids'])} | "
            f"{', '.join(capability['symbols'])} |"
        )
    for repository in repositories:
        lines.extend(["", f"## {repository['source_id']} — {repository['repository']}@{repository['source_ref']}"])
        lines.append(
            f"Scanned {repository['source_files_scanned']}/{repository['source_file_candidates']} "
            f"source files; {repository['source_scan_bytes']} bytes; "
            f"source_scan_truncated={str(repository['source_scan_truncated']).lower()}, "
            f"metadata_truncated={str(repository['metadata_truncated']).lower()}."
        )
        for capability, hit in sorted(repository["capabilities"].items()):
            lines.append(
                f"- **{capability}** — symbols: {', '.join(hit['symbols'])}; "
                f"paths: {', '.join(hit['paths'])}"
            )
    md_path = output / "source-api-index.md"
    md_temp = output / ".source-api-index.md.tmp"
    md_temp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(md_temp, md_path)


PINNED_CRATE_ARCHIVES = {
    "windows-sys-0.52.0": {
        "repository": "microsoft/windows-rs",
        "crate": "windows-sys",
        "version": "0.52.0",
        "archive_url": "https://static.crates.io/crates/windows-sys/windows-sys-0.52.0.crate",
        "archive_sha256": "282be5f36a8ce781fad8c8ae18fa3f9beff57ec1b52cb3de0789201425d9a33d",
    },
    "windows-sys-0.59.0": {
        "repository": "microsoft/windows-rs",
        "crate": "windows-sys",
        "version": "0.59.0",
        "archive_url": "https://static.crates.io/crates/windows-sys/windows-sys-0.59.0.crate",
        "archive_sha256": "1e38bc4d79ed67fd075bcc251a1c39b32a1776bbe92e5bef1f0bf1f8c531853b",
    },
    "windows-sys-0.61.2": {
        "repository": "microsoft/windows-rs",
        "crate": "windows-sys",
        "version": "0.61.2",
        "archive_url": "https://static.crates.io/crates/windows-sys/windows-sys-0.61.2.crate",
        "archive_sha256": "ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc",
    },
    "windows-sys-0.101.0": {
        "repository": "microsoft/windows-rs",
        "crate": "windows-sys",
        "version": "0.101.0",
        "archive_url": "https://static.crates.io/crates/windows-sys/windows-sys-0.101.0.crate",
        "archive_sha256": "eed2df9f5f458664c87437f6758f0d93085b06433bf66b2b84c23c19f3d2012c",
    },
}
PINNED_SOURCE_REVISIONS = {
    "microsoft/win32metadata": {
        "ref": "v71.0.52-preview",
        "commit_sha": "91b85c95305645db8495f88c016dde0a1f324aab",
    },
}
PINNED_GITHUB_SOURCES = {
    "win32metadata-v71.0.52-preview": {
        "repository": "microsoft/win32metadata",
        "version": "v71.0.52-preview",
        **PINNED_SOURCE_REVISIONS["microsoft/win32metadata"],
    },
}


def validate_selection_catalog(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    candidates = catalog.get("sources")
    expected_ids = set(PINNED_CRATE_ARCHIVES) | set(PINNED_GITHUB_SOURCES)
    if not isinstance(candidates, list) or len(candidates) != len(expected_ids):
        raise ValueError("catalog must contain exactly the five selected Windows source archives")
    source_ids = [item.get("source_id") for item in candidates if isinstance(item, dict)]
    if len(source_ids) != len(candidates) or len(set(source_ids)) != len(source_ids):
        raise ValueError("catalog contains invalid or duplicate source IDs")
    if set(source_ids) != expected_ids:
        raise ValueError("catalog differs from the fixed five-archive source allowlist")
    repositories = {item.get("repository") for item in candidates}
    if repositories != {"microsoft/windows-rs", "microsoft/win32metadata"}:
        raise ValueError("catalog must use only the two selected upstream repositories")

    for candidate in candidates:
        source_id = candidate["source_id"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,80}", source_id):
            raise ValueError("catalog contains an unsafe source ID")
        if source_id in PINNED_CRATE_ARCHIVES:
            expected = PINNED_CRATE_ARCHIVES[source_id]
            for key, value in expected.items():
                if candidate.get(key) != value:
                    raise ValueError(f"{source_id}: {key} differs from the fixed crate archive pin")
            if candidate.get("source_type") != "crates_io":
                raise ValueError(f"{source_id}: source_type must be crates_io")
        else:
            expected = PINNED_GITHUB_SOURCES[source_id]
            for key, value in expected.items():
                if candidate.get(key) != value:
                    raise ValueError(f"{source_id}: {key} differs from the fixed GitHub source pin")
            if candidate.get("source_type") != "github":
                raise ValueError(f"{source_id}: source_type must be github")
    return candidates


def resolve_source_revision(
    repository: str, candidate: dict[str, Any], token: str
) -> dict[str, Any]:
    """Resolve an exact commit or tag and reject any source revision drift."""
    pin = PINNED_SOURCE_REVISIONS.get(repository)
    ref = candidate.get("ref")
    expected_sha = candidate.get("commit_sha")
    if (
        pin is None
        or not isinstance(ref, str)
        or not isinstance(expected_sha, str)
        or not re.fullmatch(r"[0-9a-f]{40}", expected_sha)
        or ref != pin["ref"]
        or expected_sha != pin["commit_sha"]
    ):
        raise ValueError(f"{repository}: source ref and commit SHA must match the fixed allowlist")

    if re.fullmatch(r"[0-9a-f]{40}", ref):
        resolved_sha = ref
    else:
        if not re.fullmatch(r"[A-Za-z0-9._+-]+", ref):
            raise ValueError(f"{repository}: invalid immutable tag name")
        tag_ref = request_json(
            f"https://api.github.com/repos/{repository}/git/ref/tags/{urllib.parse.quote(ref, safe='')}",
            token,
        )
        if tag_ref.get("ref") != f"refs/tags/{ref}":
            raise ValueError(f"{repository}: GitHub did not return the exact tag ref")
        target = tag_ref.get("object") or {}
        for _ in range(4):
            object_type = target.get("type")
            object_sha = target.get("sha")
            if object_type == "commit":
                resolved_sha = object_sha
                break
            if object_type != "tag" or not isinstance(object_sha, str):
                raise ValueError(f"{repository}@{ref}: tag does not resolve to a commit")
            tag_object = request_json(
                f"https://api.github.com/repos/{repository}/git/tags/{object_sha}", token
            )
            target = tag_object.get("object") or {}
        else:
            raise ValueError(f"{repository}@{ref}: annotated tag nesting limit exceeded")

    if resolved_sha != expected_sha:
        raise ValueError(f"{repository}@{ref}: immutable commit SHA mismatch")
    commit = request_json(
        f"https://api.github.com/repos/{repository}/commits/{expected_sha}", token
    )
    if commit.get("sha") != expected_sha:
        raise ValueError(f"{repository}: commit metadata SHA mismatch")
    return commit


def verify_archive_checksum(source_id: str, actual_sha256: str, expected_sha256: str | None) -> None:
    if expected_sha256 and actual_sha256 != expected_sha256:
        raise ValueError(f"{source_id}: downloaded archive SHA-256 differs from Cargo.lock")


def parse_cargo_license_expression(manifest_text: str) -> str:
    match = re.search(r"(?m)^\s*license\s*=\s*[\"']([^\"']+)[\"']", manifest_text)
    if not match:
        raise ValueError("Cargo.toml has no license expression")
    return match.group(1)


def acquire_one(candidate: dict[str, Any], output: Path, token: str) -> dict[str, Any]:
    source_id = candidate["source_id"]
    source_type = candidate["source_type"]
    repository = candidate["repository"]
    if source_type == "crates_io":
        pin = PINNED_CRATE_ARCHIVES[source_id]
        archive_url = pin["archive_url"]
        expected_archive_sha256 = pin["archive_sha256"]
        source_ref = pin["version"]
        commit_sha = None
        commit_url = None
        metadata: dict[str, Any] = {}
        license_data: dict[str, Any] = {}
        archived = False
        archive_suffix = ".crate"
    elif source_type == "github":
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("invalid owner/repository identifier")
        metadata = request_json(f"https://api.github.com/repos/{repository}", token)
        commit = resolve_source_revision(repository, candidate, token)
        commit_sha = commit["sha"]
        commit_url = commit.get("html_url")
        archive_url = f"https://codeload.github.com/{repository}/tar.gz/{commit_sha}"
        expected_archive_sha256 = None
        source_ref = candidate["ref"]
        license_data = metadata.get("license") or {}
        archived = bool(metadata.get("archived", False))
        archive_suffix = ".tar.gz"
    else:
        raise ValueError(f"{source_id}: unsupported source type")

    archive_dir = output / "sources"
    archive_dir.mkdir(parents=True, exist_ok=True)
    archive_path = archive_dir / f"{source_id}{archive_suffix}"
    metadata_dir = output / "metadata" / source_id
    try:
        parsed_url = urllib.parse.urlsplit(archive_url)
        if parsed_url.scheme != "https" or not parsed_url.hostname:
            raise ValueError("archive URL must use HTTPS")
        temporary_archive = archive_path.with_name(archive_path.name + ".curl-part")
        temporary_archive.unlink(missing_ok=True)
        command = [
            "curl", "-sSfL", "--max-redirs", "5",
            "--proto", "=https", "--proto-redir", "=https",
            "--max-filesize", str(MAX_ARCHIVE_BYTES),
            "--header", f"User-Agent: {USER_AGENT}",
            "--output", str(temporary_archive),
            "--write-out", "\\n%{url_effective}",
        ]
        proxy = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
        if proxy:
            validate_proxy_url(proxy)
            command[1:1] = ["--proxy", proxy]
        command.append(archive_url)
        result = subprocess.run(command, capture_output=True, text=True, timeout=600, check=False)
        if result.returncode != 0:
            detail = result.stderr.replace(proxy, "[redacted proxy]") if proxy else result.stderr
            raise RuntimeError(f"curl archive download failed (exit {result.returncode}): {detail.strip()}")
        effective_url = result.stdout.rsplit("\\n", 1)[-1].strip()
        effective = urllib.parse.urlsplit(effective_url)
        if (
            effective.scheme != "https"
            or effective.hostname != parsed_url.hostname
            or (effective.port or 443) != (parsed_url.port or 443)
        ):
            raise ValueError("cross-origin archive redirect rejected")
        size = temporary_archive.stat().st_size
        if size > MAX_ARCHIVE_BYTES:
            raise ValueError("archive exceeds 2 GiB compressed-size cap")
        digest = hashlib.sha256()
        with temporary_archive.open("rb") as downloaded:
            for chunk in iter(lambda: downloaded.read(1024 * 1024), b""):
                digest.update(chunk)
        os.replace(temporary_archive, archive_path)
        archive_sha256 = digest.hexdigest()
        verify_archive_checksum(source_id, archive_sha256, expected_archive_sha256)
        verify_gzip_integrity(archive_path)
        extracted, metadata_stats = extract_metadata(archive_path, metadata_dir)
        license_expression = None
        if source_type == "crates_io":
            cargo_manifest = metadata_dir / "Cargo.toml"
            if not cargo_manifest.is_file():
                raise ValueError(f"{source_id}: Cargo.toml was not extracted")
            manifest_text = cargo_manifest.read_text(encoding="utf-8")
            try:
                license_expression = parse_cargo_license_expression(manifest_text)
            except ValueError as error:
                raise ValueError(f"{source_id}: {error}") from error
            license_data = {"spdx_id": None, "name": license_expression}
    except Exception:
        archive_path.unlink(missing_ok=True)
        archive_path.with_name(archive_path.name + ".curl-part").unlink(missing_ok=True)
        raise

        verify_archive_checksum(source_id, archive_sha256, expected_archive_sha256)
        verify_gzip_integrity(archive_path)
        extracted, metadata_stats = extract_metadata(archive_path, metadata_dir)
        license_expression = None
        if source_type == "crates_io":
            cargo_manifest = metadata_dir / "Cargo.toml"
            if not cargo_manifest.is_file():
                raise ValueError(f"{source_id}: Cargo.toml was not extracted")
            manifest_text = cargo_manifest.read_text(encoding="utf-8")
            try:
                license_expression = parse_cargo_license_expression(manifest_text)
            except ValueError as error:
                raise ValueError(f"{source_id}: {error}") from error
            license_data = {"spdx_id": None, "name": license_expression}
    except Exception:
        archive_path.unlink(missing_ok=True)
        raise

    spdx = license_data.get("spdx_id") if isinstance(license_data, dict) else None
    license_status = (
        "spdx_reported_unreviewed"
        if isinstance(spdx, str) and spdx.strip() and spdx.upper() != "NOASSERTION"
        else "license_file_present_unreviewed" if extracted["license"] else "UNKNOWN"
    )
    return {
        "source_id": source_id,
        "source_type": source_type,
        "repository": repository,
        "category": candidate.get("category"),
        "reason": candidate.get("reason"),
        "version": candidate.get("version"),
        "source_ref": source_ref,
        "source_path": candidate.get("source_path"),
        "commit_sha": commit_sha,
        "commit_url": commit_url,
        "archive_url": archive_url,
        "archive_file": str(archive_path.relative_to(output)),
        "archive_size_bytes": size,
        "archive_sha256": archive_sha256,
        "expected_archive_sha256": expected_archive_sha256,
        "license_spdx_id": spdx,
        "license_name": license_data.get("name") if isinstance(license_data, dict) else None,
        "license_expression": license_expression,
        "license_status": license_status,
        "extracted_license_files": extracted["license"],
        "extracted_manifest_files": extracted["manifest"],
        "extracted_readme_files": extracted["readme"],
        **metadata_stats,
        "archived": archived,
    }

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN", "")
    direct_mode = os.environ.get("GLAFIRA_ALLOW_DIRECT_PUBLIC_PINNED_SOURCES") == "1"
    if not direct_mode and not token:
        raise SystemExit("GITHUB_TOKEN is required unless direct public pinned-source mode is enabled")
    if direct_mode and os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY"):
        raise SystemExit("direct pinned-source mode and proxy mode are mutually exclusive")
    if not direct_mode:
        proxy = os.environ.get("GLAFIRA_APPROVED_HTTPS_PROXY")
        if not proxy:
            raise SystemExit("GLAFIRA_APPROVED_HTTPS_PROXY is required for every acquisition run")
        validate_proxy_url(proxy)
        os.environ["HTTPS_PROXY"] = proxy
        os.environ["https_proxy"] = proxy
        os.environ["NO_PROXY"] = ""
        os.environ["no_proxy"] = ""
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    try:
        candidates = validate_selection_catalog(catalog)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    args.output.mkdir(parents=True, exist_ok=True)
    # A rerun must never publish leftovers from an earlier partial acquisition.
    for stale in (args.output / "sources", args.output / "metadata"):
        if stale.exists():
            shutil.rmtree(stale)
    (args.output / "inventory.json").unlink(missing_ok=True)
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 3))) as pool:
        futures = {pool.submit(acquire_one, item, args.output, token): item for item in candidates}
        for future in concurrent.futures.as_completed(futures):
            candidate = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(f"ACQUIRED {result['source_id']}@{result['source_ref']}")
            except Exception as exc:
                errors.append(f"{candidate.get('source_id', candidate['repository'])}: {exc}")
                print(f"FAILED {candidate.get('source_id', candidate['repository'])}: {exc}")
    results.sort(key=lambda item: item["source_id"])
    inventory = {
        "schema_version": 1,
        "acquired_at": datetime.now(timezone.utc).isoformat(),
        "catalog_source_count": len(candidates),
        "downloaded_count": len(results),
        "failed_count": len(errors),
        "sources": results,
        "errors": sorted(errors),
        "license_policy": "SPDX metadata and license files are unreviewed evidence, not approval.",
    }
    inventory_path = args.output / "inventory.json"
    temporary_inventory = args.output / ".inventory.json.tmp"
    temporary_inventory.write_text(
        json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    os.replace(temporary_inventory, inventory_path)
    write_source_api_index(args.output, results, errors)
    if errors:
        raise SystemExit(f"{len(errors)} source acquisitions failed; see inventory.json and source-api-index.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
