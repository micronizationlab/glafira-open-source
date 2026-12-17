#!/usr/bin/env python3
"""Verify license metadata for the complete locked Rust plugin-host graph."""

from __future__ import annotations

import json
import subprocess
import sys

MANIFEST = "apps/plugin-host-rs/Cargo.toml"
REQUIRED_DIRECT = {
    "wasmtime": "51.0.1",
    "ed25519-dalek": "2.2.0",
    "serde": "1.0.228",
    "serde_json": "1.0.149",
    "sha2": "0.10.9",
    "wat": "1.263.0",
}


def main() -> int:
    result = subprocess.run(
        [
            "cargo",
            "metadata",
            "--manifest-path",
            MANIFEST,
            "--format-version",
            "1",
            "--locked",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        return result.returncode
    try:
        metadata = json.loads(result.stdout)
        packages = metadata["packages"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        print(f"cargo metadata output is invalid: {error}", file=sys.stderr)
        return 1

    missing = [
        f"{package.get('name')}@{package.get('version')}"
        for package in packages
        if not package.get("license") and not package.get("license_file")
    ]
    if missing:
        print("Packages with no SPDX license expression or license file:", file=sys.stderr)
        for package in missing:
            print(f"  - {package}", file=sys.stderr)
        return 1

    for name, version in REQUIRED_DIRECT.items():
        if not any(
            package.get("name") == name and package.get("version") == version
            for package in packages
        ):
            print(
                f"required direct dependency pin missing from locked metadata: {name}@{version}",
                file=sys.stderr,
            )
            return 1

    print(
        f"PASS: {len(packages)} locked packages have license metadata; "
        "all reviewed direct pins match."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
