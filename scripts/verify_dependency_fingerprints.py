#!/usr/bin/env python3
"""Verify an exact, duplicate-free set of SHA-256 dependency fingerprints."""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path


_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")


def verify_manifest(root: Path | str, manifest: Path | str, expected_paths: list[str] | tuple[str, ...]) -> int:
    root_path = Path(root).resolve()
    manifest_path = Path(manifest)
    if not manifest_path.is_absolute():
        manifest_path = root_path / manifest_path
    expected = tuple(expected_paths)

    if not expected:
        raise ValueError("At least one expected dependency path is required")
    if len(set(expected)) != len(expected):
        raise ValueError("Expected dependency paths contain duplicates")
    if not manifest_path.is_file():
        raise ValueError(f"Fingerprint manifest is missing: {manifest_path}")

    entries: dict[str, str] = {}
    for line_number, raw_line in enumerate(manifest_path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2 or not _SHA256.fullmatch(parts[0]):
            raise ValueError(f"Invalid fingerprint entry at {manifest_path}:{line_number}")
        digest, relative_path = parts
        relative_path = relative_path.strip()
        if relative_path.startswith("*"):
            relative_path = relative_path[1:]
        if relative_path in entries:
            raise ValueError(f"Duplicate fingerprint entry for {relative_path}")
        entries[relative_path] = digest.lower()

    expected_set = set(expected)
    actual_set = set(entries)
    if actual_set != expected_set:
        missing = sorted(expected_set - actual_set)
        unexpected = sorted(actual_set - expected_set)
        raise ValueError(f"Fingerprint path set mismatch; missing={missing}, unexpected={unexpected}")

    for relative_path in expected:
        candidate = (root_path / relative_path).resolve()
        try:
            candidate.relative_to(root_path)
        except ValueError as error:
            raise ValueError(f"Dependency path escapes root: {relative_path}") from error
        if not candidate.is_file():
            raise ValueError(f"Required dependency file is missing: {relative_path}")
        actual_digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
        if actual_digest != entries[relative_path]:
            raise ValueError(f"Dependency fingerprint mismatch: {relative_path}")

    return len(expected)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Root against which manifest paths are resolved")
    parser.add_argument("--manifest", required=True, help="SHA-256 manifest path, relative to --root")
    parser.add_argument("--expected", action="append", required=True, help="Required path; repeat for every pinned file")
    args = parser.parse_args()
    try:
        count = verify_manifest(args.root, args.manifest, args.expected)
    except (OSError, ValueError) as error:
        print(f"DEPENDENCY FINGERPRINT ERROR: {error}", file=sys.stderr)
        return 1
    print(f"Verified exactly {count} dependency fingerprint(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
