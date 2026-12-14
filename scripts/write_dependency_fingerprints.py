#!/usr/bin/env python3
"""Write the exact Android Gradle dependency fingerprint manifest for candidate promotion."""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import tempfile
from pathlib import Path


EXPECTED_PATHS = (
    "gradle/verification-metadata.xml",
    "app/gradle.lockfile",
)
DEFAULT_MANIFEST = "gradle/dependency-metadata.sha256"


def write_manifest(root: Path | str, manifest: Path | str = DEFAULT_MANIFEST) -> int:
    root_path = Path(root).resolve()
    manifest_path = Path(manifest)
    if not manifest_path.is_absolute():
        manifest_path = root_path / manifest_path
    manifest_parent = manifest_path.parent.resolve()
    try:
        manifest_parent.relative_to(root_path)
    except ValueError as error:
        raise ValueError("Fingerprint manifest path escapes the Android root") from error
    if manifest_path.is_symlink():
        raise ValueError("Fingerprint manifest must not be a symbolic link")
    if not manifest_parent.is_dir():
        raise ValueError("Fingerprint manifest directory does not exist")

    entries: list[str] = []
    for relative_path in EXPECTED_PATHS:
        candidate = root_path / relative_path
        if candidate.is_symlink():
            raise ValueError(f"Dependency file must not be a symbolic link: {relative_path}")
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root_path)
        except ValueError as error:
            raise ValueError(f"Dependency path escapes Android root: {relative_path}") from error
        if not resolved.is_file():
            raise ValueError(f"Required dependency file is missing: {relative_path}")
        digest = hashlib.sha256(resolved.read_bytes()).hexdigest()
        entries.append(f"{digest} {relative_path}")

    content = "\n".join(entries) + "\n"
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        dir=manifest_parent,
        prefix=".dependency-metadata.",
        suffix=".tmp",
        delete=False,
    ) as temporary:
        temporary.write(content)
        temporary_path = Path(temporary.name)
    try:
        os.replace(temporary_path, manifest_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return len(entries)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="apps/android", help="Android project root")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST, help="Manifest path relative to --root")
    args = parser.parse_args()
    try:
        count = write_manifest(args.root, args.manifest)
    except (OSError, ValueError) as error:
        print(f"DEPENDENCY FINGERPRINT WRITE ERROR: {error}", file=sys.stderr)
        return 1
    print(f"Wrote exactly {count} Android dependency fingerprint(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
