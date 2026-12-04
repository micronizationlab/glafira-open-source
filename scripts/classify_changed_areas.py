#!/usr/bin/env python3
"""Deterministic changed-path classifier for PR Gate; no GitHub API access."""
from __future__ import annotations

import argparse
import json
from pathlib import PurePosixPath

AREAS = ("architecture", "licenses", "accessibility", "policy", "android")


def classify_path(path: str) -> set[str]:
    p = path.replace("\\", "/")
    if p.startswith("./"):
        p = p[2:]
    selected: set[str] = set()
    if (p in {"MASTER_ARCHITECTURE.md", "MASTER_ROADMAP.md", "SUBPROJECTS.md"}
        or p.startswith(("docs/architecture/", "03-memory-knowledge/",
                         "04-workflow-task-management/", "07-device-bridge-network/",
                         "08-data-backup/", "09-client-applications-ui/"))
        or p in {"scripts/validate_architecture_contracts.py",
                 ".github/workflows/architecture-contract-check.yml",
                 ".github/workflows/pr-gate.yml"}):
        selected.add("architecture")
    if (p.startswith("docs/dependencies/") or
        p in {"docs/architecture/MODEL_LICENSE_LEDGER.md", "LICENSE_POLICY.md",
              "apps/android/app/src/main/assets/model-manifest.json",
              "docs/design/asset-ledger.csv", "scripts/check_licenses.py",
              ".github/workflows/check-licenses.yml", ".github/workflows/pr-gate.yml"} or
        any(token in PurePosixPath(p).name.lower() for token in ("bom", "lock")) or
        p.endswith((".gradle", ".gradle.kts", ".cdx.json", ".toml")) or
        PurePosixPath(p).name in {"package.json", "package-lock.json", "pnpm-lock.yaml",
                                  "Cargo.toml", "Cargo.lock", "requirements.txt",
                                  "poetry.lock", "Pipfile.lock"}):
        selected.add("licenses")
    if (p.startswith("docs/design/accessibility/") or
        p in {"docs/design/tokens.json", "docs/design/tokens.schema.json",
              "scripts/verify_wcag_contrast.py", "scripts/validate_design_tokens.py",
              ".github/workflows/accessibility-check.yml", ".github/workflows/pr-gate.yml"}):
        selected.add("accessibility")
    if (p == ".github/ai-policy.json" or p.startswith("scripts/bots/") or
        p in {".github/workflows/trusted-pr-policy-audit.yml",
              ".github/workflows/review-event-relay.yml", ".github/workflows/pr-gate.yml"}):
        selected.add("policy")
    if (p.startswith(("apps/android/", "gradle/")) or
        p in {"gradle.properties", "settings.gradle", "settings.gradle.kts",
              "build.gradle", "build.gradle.kts", "gradlew", "gradlew.bat",
              ".github/workflows/pr-gate.yml"}):
        selected.add("android")
    return selected


def classify_paths(paths: list[str]) -> dict[str, bool]:
    selected = {area: False for area in AREAS}
    for path in paths:
        for area in classify_path(path):
            selected[area] = True
    return selected


def main() -> int:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--paths-json", help="JSON array of changed repository-relative paths")
    source.add_argument("--stdin-nul", action="store_true", help="Read NUL-delimited paths from stdin")
    args = parser.parse_args()
    import sys
    try:
        paths = (sys.stdin.buffer.read().decode("utf-8", errors="surrogateescape").split("\\0")
                 if args.stdin_nul else json.loads(args.paths_json))
    except json.JSONDecodeError as exc:
        parser.error(f"--paths-json is not valid JSON: {exc}")
    if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
        parser.error("paths must be an array of strings")
    paths = [path for path in paths if path]
    print(json.dumps(classify_paths(paths), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
