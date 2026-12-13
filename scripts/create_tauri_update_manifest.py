#!/usr/bin/env python3
"""Build a minimal Tauri static updater manifest from one signed Windows NSIS bundle."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from urllib.parse import quote

NUMERIC = r"(?:0|[1-9][0-9]*)"
PRERELEASE_IDENTIFIER = r"(?:0|[1-9][0-9]*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
BUILD_IDENTIFIER = r"[0-9A-Za-z-]+"
SEMVER = re.compile(
    rf"^v?{NUMERIC}\.{NUMERIC}\.{NUMERIC}"
    rf"(?:-{PRERELEASE_IDENTIFIER}(?:\.{PRERELEASE_IDENTIFIER})*)?"
    rf"(?:\+{BUILD_IDENTIFIER}(?:\.{BUILD_IDENTIFIER})*)?$"
)
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def build_manifest(version: str, repository: str, artifact: Path, signature_file: Path) -> dict:
    if not SEMVER.fullmatch(version):
        raise ValueError("version must be a valid SemVer tag (for example v1.2.3)")
    if not REPOSITORY.fullmatch(repository):
        raise ValueError("repository must be owner/name")
    if artifact.suffix.lower() != ".zip" or ".nsis." not in artifact.name.lower():
        raise ValueError("artifact must be the Tauri Windows NSIS updater .zip bundle")
    if signature_file != Path(str(artifact) + ".sig"):
        raise ValueError("signature file must be the exact artifact .sig sidecar")
    if not artifact.is_file() or artifact.stat().st_size == 0:
        raise ValueError("signed updater artifact is missing or empty")
    if not signature_file.is_file():
        raise ValueError("signature sidecar is missing")
    signature = signature_file.read_text(encoding="utf-8").strip()
    if not signature:
        raise ValueError("signature sidecar is empty or malformed")

    tag = version if version.startswith("v") else "v" + version
    asset_name = quote(artifact.name, safe="")
    url = f"https://github.com/{repository}/releases/download/{quote(tag, safe='')}/{asset_name}"
    return {
        "version": version[1:] if version.startswith("v") else version,
        "notes": "GLAFIRA Windows Desktop signed update.",
        "platforms": {
            "windows-x86_64": {
                "signature": signature,
                "url": url,
            }
        },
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
