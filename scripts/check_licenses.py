#!/usr/bin/env python3
"""Strict structural license/provenance checks for ledgers and CycloneDX SBOMs.

This tool does not determine legal compatibility. It detects missing or unknown
license/provenance data and requires human review records.
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPENDENCY_LEDGER = ROOT / "docs/dependencies/dependency-ledger.csv"
ASSET_LEDGER = ROOT / "docs/design/asset-ledger.csv"
MODEL_MANIFEST = ROOT / "apps/android/app/src/main/assets/model-manifest.json"
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_DEPENDENCY = {
    "component_id", "component_name", "upstream_url", "version_or_commit",
    "component_type", "direct_or_transitive", "license_spdx",
    "license_evidence_url", "platforms", "distribution_mode", "review_status",
}
REQUIRED_ASSET = {
    "asset_id", "asset_type", "name", "source_url", "version_or_revision",
    "license_id", "license_source_url", "permitted_use", "target_platforms",
    "review_status",
}
MANIFEST_NAMES = {
    "package.json", "pnpm-lock.yaml", "package-lock.json", "Cargo.toml",
    "Cargo.lock", "requirements.txt", "poetry.lock", "Pipfile.lock",
    "build.gradle", "build.gradle.kts", "settings.gradle.kts",
    "libs.versions.toml",
}
UNRESOLVED = {"", "UNKNOWN", "TBD", "NOASSERTION", "NONE"}


def read_ledger(path: Path, required: set[str], label: str) -> list[dict[str, str]]:
    if not path.exists():
        raise ValueError(f"missing {label}: {path.relative_to(ROOT)}")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        headers = set(reader.fieldnames or [])
        missing = required - headers
        if missing:
            raise ValueError(f"{label}: missing columns: {', '.join(sorted(missing))}")
        return [row for row in reader if any((v or "").strip() for v in row.values())]


def check_rows(rows: list[dict[str, str]], required_fields: set[str], label: str) -> list[str]:
    errors = []
    for number, row in enumerate(rows, start=2):
        missing = [field for field in required_fields if not (row.get(field) or "").strip()]
        if missing:
            errors.append(f"{label} row {number}: empty fields: {', '.join(sorted(missing))}")
        license_value = (row.get("license_spdx") or row.get("license_id") or "").strip()
        if license_value.upper() in UNRESOLVED:
            errors.append(f"{label} row {number}: unresolved license identifier")
    return errors


def check_model_manifest(data: dict | None = None) -> list[str]:
    """Require exact expected model digests and explicit release gating."""
    errors = []
    if data is None:
        try:
            data = json.loads(MODEL_MANIFEST.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            return [f"Android model manifest: cannot read valid UTF-8 JSON: {exc}"]
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        return ["Android model manifest: schema_version must be 1"]
    models = data.get("models")
    if not isinstance(models, list) or not models:
        return ["Android model manifest: models must be a non-empty array"]
    required = {
        "id", "source_url", "source_revision", "file_name", "quantization",
        "expected_sha256", "sha256_verified", "sha256_evidence_url", "license_id",
        "license_evidence_url", "permitted_use", "release_status",
    }
    for index, model in enumerate(models):
        label = f"Android model manifest model {index + 1}"
        if not isinstance(model, dict):
            errors.append(f"{label}: entry must be an object")
            continue
        missing = sorted(
            key for key in required
            if key != "sha256_verified"
            and (not isinstance(model.get(key), str) or not model[key].strip())
        )
        if missing:
            errors.append(f"{label}: missing fields: {', '.join(missing)}")
            continue
        if "sha256_verified" not in model:
            errors.append(f"{label}: missing field: sha256_verified")
            continue
        sha256_verified = model.get("sha256_verified")
        if not isinstance(sha256_verified, bool):
            errors.append(f"{label}: sha256_verified must be a boolean")
            continue
        if not isinstance(model["expected_sha256"], str) or not SHA256_PATTERN.fullmatch(model["expected_sha256"]):
            errors.append(f"{label}: expected_sha256 must be exactly 64 lowercase hexadecimal characters")
        if model["license_id"].strip().upper() in UNRESOLVED:
            errors.append(f"{label}: unresolved license identifier")
        if not str(model["license_evidence_url"]).startswith("https://"):
            errors.append(f"{label}: license_evidence_url must be HTTPS")
        if not str(model["sha256_evidence_url"]).startswith("https://"):
            errors.append(f"{label}: sha256_evidence_url must be HTTPS")
        if not sha256_verified and not str(model["release_status"]).startswith("blocked"):
            errors.append(f"{label}: unverified model digest must remain release-blocked")
        if sha256_verified and "digest-verification" in str(model["release_status"]):
            errors.append(f"{label}: verified model digest cannot remain blocked for digest verification")
    return errors


def scan_sboms() -> tuple[int, list[str]]:
    files = sorted(ROOT.rglob("*.cdx.json"))
    files += sorted(p for p in ROOT.rglob("*bom*.json") if p not in files)
    errors = []
    components_seen = set()
    count = 0
    for path in files:
        try:
            bom = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.relative_to(ROOT)}: cannot parse SBOM: {exc}")
            continue
        if bom.get("bomFormat") != "CycloneDX":
            continue
        for component in bom.get("components", []):
            count += 1
            identity = (component.get("purl") or component.get("bom-ref") or
                        f"{component.get('name')}@{component.get('version')}")
            if identity in components_seen:
                errors.append(f"duplicate SBOM component identity: {identity}")
            components_seen.add(identity)
            licenses = component.get("licenses") or []
            if not licenses:
                errors.append(f"{path.relative_to(ROOT)}: {identity}: missing license declaration")
                continue
            resolved = False
            for entry in licenses:
                if entry.get("expression"):
                    value = entry["expression"].strip()
                else:
                    license_data = entry.get("license") or {}
                    value = (license_data.get("id") or license_data.get("name") or "").strip()
                if value and value.upper() not in UNRESOLVED:
                    resolved = True
            if not resolved:
                errors.append(f"{path.relative_to(ROOT)}: {identity}: license is unresolved")
    return count, errors


def model_manifest_entry_count(data) -> int:
    """Count entries only when the manifest declares a model array."""
    if not isinstance(data, dict):
        return 0
    models = data.get("models")
    return len(models) if isinstance(models, list) else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    errors = []
    try:
        deps = read_ledger(DEPENDENCY_LEDGER, REQUIRED_DEPENDENCY, "dependency ledger")
        assets = read_ledger(ASSET_LEDGER, REQUIRED_ASSET, "asset ledger")
        errors += check_rows(deps, REQUIRED_DEPENDENCY, "dependency ledger")
        errors += check_rows(assets, REQUIRED_ASSET, "asset ledger")
        sbom_count, sbom_errors = scan_sboms()
        errors += sbom_errors
        model_errors = check_model_manifest()
        errors += model_errors

        manifests = [p for p in ROOT.rglob("*") if p.is_file() and p.name in MANIFEST_NAMES]
        if args.strict and manifests and sbom_count == 0:
            errors.append("build/dependency manifests exist but no CycloneDX SBOM components were found")

        print(f"Dependency ledger rows: {len(deps)}")
        print(f"Asset ledger rows: {len(assets)}")
        print(f"SBOM components inspected: {sbom_count}")
        try:
            model_data = json.loads(MODEL_MANIFEST.read_text(encoding="utf-8"))
            model_count = model_manifest_entry_count(model_data)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, AttributeError, TypeError):
            model_count = 0
        print(f"Android model manifest entries: {model_count}")
        print(f"Build manifests found: {len(manifests)}")
        if not deps and not assets and sbom_count == 0:
            print("INFO: no dependencies/assets are currently declared; no license approval is implied.")
    except (OSError, ValueError) as exc:
        errors.append(str(exc))

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("PASS: structural license/provenance checks completed. Human license review is still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
