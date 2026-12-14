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
PACKAGING_REQUIREMENTS = ROOT / "apps/mother-core/packaging-requirements.lock"
CORE_RUNTIME_REQUIREMENTS = ROOT / "apps/mother-core/requirements.lock"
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


def canonical_package_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_hash_locked_requirements(path: Path) -> list[dict[str, object]]:
    """Parse a pip requirements lock and require exact pins plus SHA-256 hashes."""
    if not path.exists():
        raise ValueError(f"missing requirements lock: {path.relative_to(ROOT)}")
    logical_lines: list[tuple[int, str]] = []
    pending = ""
    pending_line = 0
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if not pending:
            pending_line = line_number
            pending = line
        else:
            pending = f"{pending} {line}"
        if pending.endswith(chr(92)):
            pending = pending[:-1].rstrip()
            continue
        logical_lines.append((pending_line, pending))
        pending = ""
    if pending:
        raise ValueError(f"requirements lock line {pending_line}: unterminated continuation")

    requirements: list[dict[str, object]] = []
    seen: set[str] = set()
    for line_number, logical in logical_lines:
        match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9_.-]*)==([^\s]+)(.*)", logical)
        if not match:
            raise ValueError(
                f"requirements lock line {line_number}: requirement must use an exact name==version pin"
            )
        name, version, remainder = match.groups()
        canonical_name = canonical_package_name(name)
        if canonical_name in seen:
            raise ValueError(f"requirements lock line {line_number}: duplicate package {name}")
        seen.add(canonical_name)
        tokens = remainder.strip().split()
        if not tokens or any(
            not re.fullmatch(r"--hash=sha256:[0-9a-f]{64}", token) for token in tokens
        ):
            raise ValueError(
                f"requirements lock line {line_number}: every package needs one or more valid SHA-256 hashes"
            )
        requirements.append({
            "name": canonical_name,
            "version": version,
            "hashes": tuple(token.split(":", 1)[1] for token in tokens),
            "line": line_number,
        })
    if not requirements:
        raise ValueError("packaging requirements lock must not be empty")
    return requirements


def check_packaging_lock(
    dependency_rows: list[dict[str, str]],
    path: Path = PACKAGING_REQUIREMENTS,
) -> list[str]:
    """Require every hash-locked packaging package to have an exact ledger record."""
    errors: list[str] = []
    try:
        requirements = parse_hash_locked_requirements(path)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return [f"packaging requirements lock: {exc}"]

    ledger_packages: dict[str, dict[str, str]] = {}
    for row in dependency_rows:
        component_id = (row.get("component_id") or "").strip()
        if not component_id.startswith("pypi:"):
            continue
        parts = component_id.split(":")
        if len(parts) != 3:
            errors.append(f"dependency ledger: malformed PyPI component_id: {component_id}")
            continue
        name = canonical_package_name(parts[1])
        if name in ledger_packages:
            errors.append(f"dependency ledger: duplicate PyPI package record: {name}")
            continue
        ledger_packages[name] = row

    lock_names = {str(item["name"]) for item in requirements}
    for item in requirements:
        name = str(item["name"])
        version = str(item["version"])
        row = ledger_packages.get(name)
        if row is None:
            errors.append(f"packaging lock: {name}=={version} is missing from dependency-ledger.csv")
            continue
        if (row.get("version_or_commit") or "").strip() != version:
            errors.append(
                f"packaging lock: {name} version {version} does not match dependency ledger "
                f"version {(row.get('version_or_commit') or '').strip()}"
            )
        if not (row.get("license_spdx") or "").strip():
            errors.append(f"packaging lock: {name} has no license in dependency ledger")
        if not (row.get("license_evidence_url") or "").startswith("https://"):
            errors.append(f"packaging lock: {name} license evidence must be HTTPS")
        distribution_mode = (row.get("distribution_mode") or "").lower()
        if not any(marker in distribution_mode for marker in ("build-time only", "bundled runtime")):
            errors.append(
                f"packaging lock: {name} must be classified as build-time only or bundled runtime"
            )
        recorded_hashes = {
            value.strip()
            for value in (row.get("sha256_hashes") or "").split(";")
            if value.strip()
        }
        if not recorded_hashes or any(not SHA256_PATTERN.fullmatch(value) for value in recorded_hashes):
            errors.append(f"packaging lock: {name} has missing or invalid SHA-256 hashes in dependency ledger")
        elif recorded_hashes != set(item["hashes"]):
            errors.append(f"packaging lock: {name} hashes do not match dependency ledger")

    for name in sorted(set(ledger_packages) - lock_names):
        distribution_mode = (ledger_packages[name].get("distribution_mode") or "").lower()
        if "core lite wheel runtime" in distribution_mode:
            continue
        errors.append(f"dependency ledger: PyPI package {name} is not present in packaging-requirements.lock")
    return errors


def check_core_runtime_lock(
    dependency_rows: list[dict[str, str]],
    path: Path = CORE_RUNTIME_REQUIREMENTS,
) -> list[str]:
    """Validate explicitly catalogued Core Lite wheel-runtime packages against their own lock."""
    errors: list[str] = []
    try:
        requirements = parse_hash_locked_requirements(path)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return [f"Core Lite runtime requirements lock: {exc}"]

    by_name = {str(item["name"]): item for item in requirements}
    for row in dependency_rows:
        component_id = (row.get("component_id") or "").strip()
        distribution_mode = (row.get("distribution_mode") or "").lower()
        if not component_id.startswith("pypi:") or "core lite wheel runtime" not in distribution_mode:
            continue
        parts = component_id.split(":")
        if len(parts) != 3:
            errors.append(f"dependency ledger: malformed Core Lite runtime component_id: {component_id}")
            continue
        name = canonical_package_name(parts[1])
        item = by_name.get(name)
        if item is None:
            errors.append(f"dependency ledger: Core Lite runtime package {name} is not present in requirements.lock")
            continue
        version = str(item["version"])
        if (row.get("version_or_commit") or "").strip() != version:
            errors.append(
                f"Core Lite runtime lock: {name} version {version} does not match dependency ledger "
                f"version {(row.get('version_or_commit') or '').strip()}"
            )
        if not (row.get("license_spdx") or "").strip():
            errors.append(f"Core Lite runtime lock: {name} has no license in dependency ledger")
        if not (row.get("license_evidence_url") or "").startswith("https://"):
            errors.append(f"Core Lite runtime lock: {name} license evidence must be HTTPS")
        recorded_hashes = {
            value.strip()
            for value in (row.get("sha256_hashes") or "").split(";")
            if value.strip()
        }
        if not recorded_hashes or any(not SHA256_PATTERN.fullmatch(value) for value in recorded_hashes):
            errors.append(f"Core Lite runtime lock: {name} has missing or invalid SHA-256 hashes in dependency ledger")
        elif recorded_hashes != set(item["hashes"]):
            errors.append(f"Core Lite runtime lock: {name} hashes do not match dependency ledger")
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
        errors += check_packaging_lock(deps)
        errors += check_core_runtime_lock(deps)
        sbom_count, sbom_errors = scan_sboms()
        errors += sbom_errors
        model_errors = check_model_manifest()
        errors += model_errors

        manifests = [p for p in ROOT.rglob("*") if p.is_file() and p.name in MANIFEST_NAMES]
        if args.strict and manifests and sbom_count == 0:
            errors.append("build/dependency manifests exist but no CycloneDX SBOM components were found")

        print(f"Dependency ledger rows: {len(deps)}")
        try:
            packaging_count = len(parse_hash_locked_requirements(PACKAGING_REQUIREMENTS))
        except (OSError, UnicodeDecodeError, ValueError):
            packaging_count = 0
        print(f"Hash-locked Windows packaging packages inspected: {packaging_count}")
        try:
            runtime_count = len(parse_hash_locked_requirements(CORE_RUNTIME_REQUIREMENTS))
        except (OSError, UnicodeDecodeError, ValueError):
            runtime_count = 0
        print(f"Hash-locked Core Lite runtime packages inspected: {runtime_count}")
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
