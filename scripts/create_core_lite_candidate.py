#!/usr/bin/env python3
"""Create a deterministic, self-describing Windows Core Lite update archive."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath

try:
    from .create_tauri_update_manifest import SEMVER
except ImportError:  # direct script execution from the repository workflow
    from create_tauri_update_manifest import SEMVER

EXECUTABLE = "GLAFIRA-Core-Lite.exe"
RUNTIME_DIRECTORY = "_internal"
ARCHIVE_ROOT = "GLAFIRA-Core-Lite"
ARCHIVE_NAME = "GLAFIRA-Core-Lite-windows-x64.zip"
MAX_FILES = 20_000
MAX_TOTAL_BYTES = 1_500_000_000
VERSION_NORMALIZER = re.compile(r"^v")


def _is_reparse_or_symlink(path: Path) -> bool:
    metadata = path.lstat()
    if stat.S_ISLNK(metadata.st_mode):
        return True
    attributes = getattr(metadata, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return bool(attributes & reparse_flag)


def _safe_relative_path(path: Path, root: Path) -> str:
    relative = path.relative_to(root).as_posix()
    parsed = PurePosixPath(relative)
    if (
        not relative
        or parsed.is_absolute()
        or any(part in ("", ".", "..") for part in parsed.parts)
        or "\\" in relative
        or ":" in relative
        or "\x00" in relative
    ):
        raise ValueError("Core Lite package contains an unsafe relative path")
    return relative


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _inventory(source_dir: Path) -> list[dict[str, object]]:
    if not source_dir.is_dir() or _is_reparse_or_symlink(source_dir):
        raise ValueError("Core Lite source must be a regular, non-linked directory")

    root_entries = {entry.name: entry for entry in source_dir.iterdir()}
    if set(root_entries) != {EXECUTABLE, RUNTIME_DIRECTORY}:
        raise ValueError("Core Lite source must contain only the executable and _internal runtime directory")

    executable = root_entries[EXECUTABLE]
    runtime = root_entries[RUNTIME_DIRECTORY]
    if _is_reparse_or_symlink(executable) or not executable.is_file():
        raise ValueError("Core Lite executable is missing or is not a regular file")
    if executable.stat().st_size == 0:
        raise ValueError("Core Lite executable is empty")
    if _is_reparse_or_symlink(runtime) or not runtime.is_dir():
        raise ValueError("Core Lite _internal runtime directory is missing or linked")

    files: list[dict[str, object]] = []
    total_bytes = 0
    for path in sorted(source_dir.rglob("*"), key=lambda item: item.relative_to(source_dir).as_posix()):
        if _is_reparse_or_symlink(path):
            raise ValueError("Core Lite source contains a symlink or reparse point")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("Core Lite source contains a non-regular filesystem entry")
        relative = _safe_relative_path(path, source_dir)
        if relative != EXECUTABLE and not relative.startswith(RUNTIME_DIRECTORY + "/"):
            raise ValueError("Core Lite source contains an unexpected file outside _internal")
        lowered = relative.lower()
        forbidden_suffixes = (".key", ".pfx", ".p12", ".sig", ".minisig", ".sqlite", ".sqlite3", ".sqlite-wal", ".sqlite-shm", ".sqlite3-wal", ".sqlite3-shm", ".db", ".log")
        forbidden_names = {".env", ".env.local", "id_rsa", "id_ed25519", "private-key.pem", "mother-core.sqlite3", "core-lite-release.json"}
        if Path(relative).name.lower() in forbidden_names or lowered.endswith(forbidden_suffixes):
            raise ValueError("Core Lite source contains a secret, mutable data file or build diagnostic")
        size = path.stat().st_size
        total_bytes += size
        if total_bytes > MAX_TOTAL_BYTES:
            raise ValueError("Core Lite candidate exceeds the maximum uncompressed size")
        files.append({
            "path": relative,
            "sha256": _sha256(path),
            "size_bytes": size,
        })
        if len(files) > MAX_FILES:
            raise ValueError("Core Lite candidate contains too many files")

    if not any(str(item["path"]).startswith(RUNTIME_DIRECTORY + "/") for item in files):
        raise ValueError("Core Lite _internal runtime directory is empty")
    return files


def _zip_info(name: str, executable: bool = False) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = (0o100755 if executable else 0o100644) << 16
    info.flag_bits = 0
    return info


def build_candidate(source_dir: Path, version: str, output: Path) -> dict[str, object]:
    if not SEMVER.fullmatch(version):
        raise ValueError("version must be a valid SemVer release tag")
    normalized_version = VERSION_NORMALIZER.sub("", version)
    source_dir = Path(source_dir)
    if not source_dir.exists() or _is_reparse_or_symlink(source_dir):
        raise ValueError("Core Lite source must be a regular, non-linked directory")
    source_dir = source_dir.resolve(strict=True)
    output = Path(os.path.abspath(output))
    if output.name != ARCHIVE_NAME:
        raise ValueError(f"candidate archive must be named {ARCHIVE_NAME}")
    if output == source_dir or source_dir in output.parents:
        raise ValueError("candidate archive must be outside the Core Lite source directory")

    files = _inventory(source_dir)
    manifest: dict[str, object] = {
        "schema_version": 1,
        "version": normalized_version,
        "platform": "windows-x86_64",
        "runtime_root": ARCHIVE_ROOT,
        "executable": EXECUTABLE,
        "files": files,
    }
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")

    output.parent.mkdir(parents=True, exist_ok=True)
    pending = output.with_name(output.name + ".pending")
    if pending.exists() or pending.is_symlink():
        if _is_reparse_or_symlink(pending) or not pending.is_file():
            raise ValueError("candidate pending path is not a regular file")
        pending.unlink()
    if output.exists() or output.is_symlink():
        if _is_reparse_or_symlink(output) or not output.is_file():
            raise ValueError("candidate output path is not a regular file")
        output.unlink()

    try:
        with zipfile.ZipFile(pending, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9, strict_timestamps=True) as archive:
            for item in files:
                relative = str(item["path"])
                path = source_dir / Path(relative)
                archive_name = f"{ARCHIVE_ROOT}/{relative}"
                archive.writestr(
                    _zip_info(archive_name, executable=relative == EXECUTABLE),
                    path.read_bytes(),
                    compress_type=zipfile.ZIP_DEFLATED,
                    compresslevel=9,
                )
            archive.writestr(
                _zip_info(f"{ARCHIVE_ROOT}/core-lite-release.json"),
                manifest_bytes,
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            )
        with zipfile.ZipFile(pending, "r") as archive:
            bad_member = archive.testzip()
            if bad_member is not None:
                raise ValueError("candidate archive failed its internal CRC check")
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError("candidate archive contains duplicate paths")
        os.replace(pending, output)
    except Exception:
        pending.unlink(missing_ok=True)
        raise

    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = build_candidate(args.source_dir, args.version, args.output)
    print(f"CORE_LITE_CANDIDATE={args.output}")
    print(f"CORE_LITE_VERSION={manifest['version']}")
    print(f"CORE_LITE_FILES={len(manifest['files'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
