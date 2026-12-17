#!/usr/bin/env python3
"""Emit a license/provenance inventory for the isolated Tauri plugin source cache."""

from __future__ import annotations

import argparse
import json
import tomllib
from pathlib import Path
from typing import Any

UPSTREAM = "https://github.com/tauri-apps/plugins-workspace"
UPSTREAM_REF = "v2"
UPSTREAM_COMMIT = "2f35a31883636d4522bb2e2f26d3389dd5cf0be4"


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--cargo-metadata", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    root = args.root.resolve()
    cargo_manifest = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8"))
    npm_manifest = read_json(root / "package.json")
    cargo_metadata = read_json(args.cargo_metadata)
    cargo_packages = cargo_metadata.get("packages", [])
    npm_lock = read_json(root / "package-lock.json")
    npm_packages = npm_lock.get("packages", {})

    cargo_direct = cargo_manifest.get("dependencies", {})
    cargo_rows = []
    missing_license = []
    for name, requirement in sorted(cargo_direct.items()):
        version = requirement.lstrip("=")
        match = next((p for p in cargo_packages if p.get("name") == name and p.get("version") == version), None)
        if match is None:
            raise SystemExit(f"missing exact locked Cargo package: {name}@{version}")
        license_value = match.get("license") or match.get("license_file")
        if not license_value:
            missing_license.append({"ecosystem": "cargo", "name": name, "version": version})
        cargo_rows.append({
            "name": name, "version": version, "license": license_value,
            "repository": match.get("repository"), "source": match.get("source"),
        })

    npm_direct = npm_manifest.get("dependencies", {})
    npm_rows = []
    for package_name, version in sorted(npm_direct.items()):
        lock_entry = npm_packages.get(f"node_modules/{package_name}")
        package_json = root / "node_modules" / package_name / "package.json"
        if not lock_entry or lock_entry.get("version") != version or not package_json.is_file():
            raise SystemExit(f"missing exact installed NPM package: {package_name}@{version}")
        metadata = read_json(package_json)
        license_value = metadata.get("license")
        if not license_value:
            missing_license.append({"ecosystem": "npm", "name": package_name, "version": version})
        npm_rows.append({
            "name": package_name, "version": version, "license": license_value,
            "repository": metadata.get("repository"), "resolved": lock_entry.get("resolved"),
            "integrity": lock_entry.get("integrity"),
        })

    direct_names = set(cargo_direct)
    catalog_root_name = cargo_manifest.get("package", {}).get("name")
    cargo_transitive = []
    for package in cargo_packages:
        if package.get("name") in direct_names or package.get("name") == catalog_root_name:
            continue
        license_value = package.get("license") or package.get("license_file")
        if not license_value:
            missing_license.append({"ecosystem": "cargo", "name": package.get("name"), "version": package.get("version")})
        cargo_transitive.append({
            "name": package.get("name"), "version": package.get("version"),
            "license": license_value, "repository": package.get("repository"),
            "source": package.get("source"),
        })

    direct_npm_paths = {f"node_modules/{name}" for name in npm_direct}
    npm_transitive = []
    for path, entry in sorted(npm_packages.items()):
        if not path.startswith("node_modules/") or path in direct_npm_paths or not entry.get("version"):
            continue
        package_json = root / path / "package.json"
        metadata = read_json(package_json) if package_json.is_file() else {}
        license_value = metadata.get("license")
        if not license_value:
            missing_license.append({"ecosystem": "npm", "name": metadata.get("name") or path, "version": entry.get("version")})
        npm_transitive.append({
            "name": metadata.get("name") or path, "version": entry.get("version"),
            "license": license_value, "repository": metadata.get("repository"),
            "resolved": entry.get("resolved"), "integrity": entry.get("integrity"),
        })

    report = {
        "schema_version": 1, "upstream": UPSTREAM, "upstream_ref": UPSTREAM_REF,
        "upstream_commit": UPSTREAM_COMMIT, "catalog_only": True,
        "runtime_adoption_approved": False, "direct_cargo_plugins": cargo_rows,
        "direct_npm_wrappers": npm_rows, "transitive_cargo_packages": cargo_transitive,
        "transitive_npm_packages": npm_transitive, "missing_license_metadata": missing_license,
        "license_metadata_complete": not missing_license,
        "notes": [
            "Missing license metadata is unknown and must be reviewed; no license is inferred.",
            "Source acquisition does not authorize application integration or permission grants.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"PASS: {len(cargo_rows)} direct Cargo plugins, {len(npm_rows)} direct NPM wrappers; "
        f"{len(missing_license)} package entries have missing license metadata (reported, not guessed)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
