#!/usr/bin/env python3
"""Create the external download manifest for a verified signed Core Lite archive."""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote

try:
    from .create_tauri_update_manifest import REPOSITORY, SEMVER
    from .create_core_lite_candidate import ARCHIVE_ROOT, MAX_FILES, MAX_TOTAL_BYTES
except ImportError:  # direct script execution from the repository workflow
    from create_tauri_update_manifest import REPOSITORY, SEMVER
    from create_core_lite_candidate import ARCHIVE_ROOT, MAX_FILES, MAX_TOTAL_BYTES

ARTIFACT_NAME = "GLAFIRA-Core-Lite-windows-x64.zip"
MANIFEST_PATH = f"{ARCHIVE_ROOT}/core-lite-release.json"
VERSION_COMMENT = re.compile(r"(?:^|\s)version:([^\s]+)$")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_member(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or "\\" in name
        or ":" in name
        or any(part in ("", ".", "..") for part in path.parts)
    ):
        raise ValueError("Core Lite archive contains an unsafe path")
    return path


def validate_candidate_archive(artifact: Path, expected_version: str) -> dict[str, object]:
    try:
        with zipfile.ZipFile(artifact, "r") as archive:
            infos = archive.infolist()
            if not infos or len(infos) > MAX_FILES + 1:
                raise ValueError("Core Lite archive has an invalid file count")
            names: set[str] = set()
            total_bytes = 0
            for info in infos:
                path = _safe_member(info.filename)
                if info.is_dir() or info.filename in names:
                    raise ValueError("Core Lite archive contains directories or duplicate paths")
                names.add(info.filename)
                mode = (info.external_attr >> 16) & 0o170000
                if mode == stat.S_IFLNK:
                    raise ValueError("Core Lite archive contains a symbolic link")
                if not info.filename.startswith(ARCHIVE_ROOT + "/"):
                    raise ValueError("Core Lite archive contains a file outside its runtime root")
                total_bytes += info.file_size
                if total_bytes > MAX_TOTAL_BYTES + 8 * 1024 * 1024:
                    raise ValueError("Core Lite archive exceeds the maximum uncompressed size")

            if MANIFEST_PATH not in names:
                raise ValueError("Core Lite archive is missing its internal release manifest")
            manifest_info = archive.getinfo(MANIFEST_PATH)
            if manifest_info.file_size > 8 * 1024 * 1024:
                raise ValueError("Core Lite internal release manifest is oversized")
            manifest = json.loads(archive.read(MANIFEST_PATH).decode("utf-8"))
            expected_keys = {
                "schema_version", "version", "platform", "runtime_root", "executable", "files"
            }
            if not isinstance(manifest, dict) or set(manifest) != expected_keys:
                raise ValueError("Core Lite internal manifest has an unknown or incomplete schema")
            if (
                isinstance(manifest["schema_version"], bool)
                or manifest["schema_version"] != 1
                or manifest["version"] != expected_version
                or manifest["platform"] != "windows-x86_64"
                or manifest["runtime_root"] != ARCHIVE_ROOT
                or manifest["executable"] != "GLAFIRA-Core-Lite.exe"
            ):
                raise ValueError("Core Lite internal manifest version or platform does not match the release")
            file_entries = manifest["files"]
            if not isinstance(file_entries, list) or not file_entries or len(file_entries) > MAX_FILES:
                raise ValueError("Core Lite internal file manifest is empty or oversized")

            expected_names = {MANIFEST_PATH}
            seen_paths: set[str] = set()
            ordered_paths: list[str] = []
            for entry in file_entries:
                if not isinstance(entry, dict) or set(entry) != {"path", "sha256", "size_bytes"}:
                    raise ValueError("Core Lite internal file entry has an invalid schema")
                relative = entry["path"]
                if not isinstance(relative, str):
                    raise ValueError("Core Lite internal file path is not text")
                relative_path = _safe_member(relative)
                if relative_path.is_absolute() or relative_path.parts[0] not in {
                    "GLAFIRA-Core-Lite.exe", "_internal"
                }:
                    raise ValueError("Core Lite internal file path is outside the runtime allowlist")
                if relative in seen_paths:
                    raise ValueError("Core Lite internal file manifest contains duplicate paths")
                seen_paths.add(relative)
                ordered_paths.append(relative)
                lowered = relative.lower()
                forbidden_suffixes = (".key", ".pfx", ".p12", ".sig", ".minisig", ".sqlite", ".sqlite3", ".sqlite-wal", ".sqlite-shm", ".sqlite3-wal", ".sqlite3-shm", ".db", ".log")
                forbidden_names = {".env", ".env.local", "id_rsa", "id_ed25519", "private-key.pem", "mother-core.sqlite3", "core-lite-release.json"}
                if Path(relative).name.lower() in forbidden_names or lowered.endswith(forbidden_suffixes):
                    raise ValueError("Core Lite archive contains a secret, mutable data file or build diagnostic")
                if not (
                    relative == "GLAFIRA-Core-Lite.exe"
                    or relative.startswith("_internal/")
                ):
                    raise ValueError("Core Lite internal file path is outside the runtime allowlist")
                expected_names.add(f"{ARCHIVE_ROOT}/{relative}")
                digest = entry["sha256"]
                size = entry["size_bytes"]
                if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                    raise ValueError("Core Lite internal file checksum is invalid")
                if not isinstance(size, int) or isinstance(size, bool) or size < 0:
                    raise ValueError("Core Lite internal file size is invalid")
                try:
                    member = archive.getinfo(f"{ARCHIVE_ROOT}/{relative}")
                except KeyError as exc:
                    raise ValueError("Core Lite internal manifest references a missing file") from exc
                member_digest = hashlib.sha256()
                member_size = 0
                with archive.open(member, "r") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        member_digest.update(chunk)
                        member_size += len(chunk)
                if member_size != size or member_digest.hexdigest() != digest:
                    raise ValueError("Core Lite archive file does not match its internal checksum")
            if (
                ordered_paths != sorted(ordered_paths)
                or "GLAFIRA-Core-Lite.exe" not in seen_paths
                or not any(path.startswith("_internal/") for path in seen_paths)
                or expected_names != names
            ):
                raise ValueError("Core Lite archive contents do not match the internal file manifest")
            bad_member = archive.testzip()
            if bad_member is not None:
                raise ValueError("Core Lite archive failed its CRC check")
            return manifest
    except (OSError, zipfile.BadZipFile, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Core Lite candidate archive is malformed") from exc


def build_manifest(version: str, repository: str, artifact: Path, signature_file: Path) -> dict[str, object]:
    if not SEMVER.fullmatch(version):
        raise ValueError("version must be a valid SemVer release tag")
    if not REPOSITORY.fullmatch(repository):
        raise ValueError("repository must be owner/name")
    if artifact.name != ARTIFACT_NAME:
        raise ValueError("artifact must be the standalone Windows x64 Core Lite candidate archive")
    if signature_file != Path(str(artifact) + ".sig"):
        raise ValueError("signature file must be the exact artifact .sig sidecar")
    if not artifact.is_file() or artifact.stat().st_size == 0:
        raise ValueError("Core Lite candidate archive is missing or empty")
    if not signature_file.is_file() or signature_file.stat().st_size == 0:
        raise ValueError("Core Lite signature sidecar is missing or empty")

    normalized_version = version[1:] if version.startswith("v") else version
    validate_candidate_archive(artifact, normalized_version)

    encoded_signature = signature_file.read_bytes().strip()
    try:
        signature = base64.b64decode(encoded_signature, validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError) as exc:
        raise ValueError("Tauri .sig sidecar must contain a base64-encoded Minisign signature") from exc
    trusted_comments = [
        line.removeprefix("trusted comment: ").strip()
        for line in signature.splitlines()
        if line.startswith("trusted comment: ")
    ]
    if len(trusted_comments) != 1:
        raise ValueError("signature must contain exactly one Minisign trusted comment")
    signed_versions = VERSION_COMMENT.findall(trusted_comments[0])
    if signed_versions != [normalized_version]:
        raise ValueError("Minisign trusted comment must bind exactly the release version")

    tag = version if version.startswith("v") else "v" + version
    encoded_tag = quote(tag, safe="")
    asset_name = quote(artifact.name, safe="")
    signature_name = quote(signature_file.name, safe="")
    release_root = f"https://github.com/{repository}/releases/download/{encoded_tag}"
    return {
        "schema_version": 1,
        "version": normalized_version,
        "platform": "windows-x86_64",
        "artifact": artifact.name,
        "url": f"{release_root}/{asset_name}",
        "signature_format": "minisign",
        "signature_url": f"{release_root}/{signature_name}",
        "signature_version_bound": True,
        "sha256": _sha256(artifact),
        "size_bytes": artifact.stat().st_size,
        "internal_manifest": MANIFEST_PATH,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--signature", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = build_manifest(args.version, args.repository, args.artifact, args.signature)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
