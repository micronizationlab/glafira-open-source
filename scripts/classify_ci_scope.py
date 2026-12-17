#!/usr/bin/env python3
"""Select the minimum required PR checks from the changed repository paths.

Unknown paths fail closed to the complete Fast CI matrix. This classifier only
selects checks; it never marks a check as passed or skips a check for a changed
component.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


FLAGS = (
    "run_android",
    "run_core_lite",
    "run_desktop",
    "run_architecture",
    "run_license",
    "run_design",
    "run_python_tests",
    "run_plugin_host_tests",
    "run_rust_plugin_host_tests",
)


def _all_checks() -> dict[str, bool]:
    return {name: True for name in FLAGS}


def classify_paths(paths: list[str]) -> dict[str, bool]:
    """Return the smallest safe check set for a non-empty changed-path list."""
    if not paths:
        return _all_checks()

    selected = {name: False for name in FLAGS}
    for raw_path in paths:
        path = raw_path.replace("\\", "/")
        while path.startswith("./"):
            path = path[2:]

        # Autonomy task contracts are governance inputs, not application code;
        # do not fan them out to platform builds.
        if (
            path == ".autonomy/README.md"
            or path.startswith(".autonomy/tasks/active/")
            or path.startswith(".autonomy/tasks/pending-backend/")
            or path.startswith(".autonomy/tasks/completed/")
        ):
            continue

        # Documentation-only changes do not trigger application builds.
        if path.startswith("docs/architecture/"):
            selected["run_architecture"] = True
            continue
        if path == "docs/design/tokens.json":
            selected["run_design"] = True
            continue
        if path.startswith("docs/design/"):
            selected["run_design"] = True
            if path != "docs/design/tokens.json":
                selected["run_license"] = True
            continue
        if path.startswith("docs/dependencies/"):
            selected["run_license"] = True
            continue
        if path.startswith("docs/"):
            continue

        # Markdown and plain-text files are documentation even when colocated
        # with an application; do not trigger that application's build matrix.
        if path.lower().endswith((".md", ".rst", ".txt")):
            continue
        if path in {
            "AGENTS.md", "README.md", "CONTRIBUTING.md", "SECURITY.md",
            "CODE_OF_CONDUCT.md", "CHANGELOG.md", "LICENSE", "NOTICE",
        } or path.startswith("LICENSE.") or path.startswith("NOTICE.") or (
            "/" not in path
            and path.lower().endswith((".md", ".rst", ".txt"))
        ) or path.startswith(".github/ISSUE_TEMPLATE/") or path.startswith(
            ".github/PULL_REQUEST_TEMPLATE"
        ):
            continue

        # Workflow and contract changes can affect every build and policy gate.
        if path.startswith(".github/workflows/"):
            return _all_checks()
        if path.startswith(("contracts/", "schemas/", "api/")):
            selected.update({
                "run_android": True,
                "run_core_lite": True,
                "run_desktop": True,
                "run_architecture": True,
                "run_python_tests": True,
            })
            continue

        if path.startswith("apps/android/"):
            selected.update({
                "run_android": True,
                "run_architecture": True,
                "run_license": True,
            })
            continue
        if path.startswith("apps/plugin-host-rs/"):
            selected.update({
                "run_architecture": True,
                "run_license": True,
                "run_rust_plugin_host_tests": True,
            })
            continue
        if path.startswith("apps/plugin-host/"):
            selected.update({
                "run_architecture": True,
                "run_license": True,
                "run_plugin_host_tests": True,
            })
            continue
        if path.startswith("apps/mother-core/"):
            selected.update({
                "run_core_lite": True,
                "run_architecture": True,
                "run_license": True,
            })
            continue
        if path.startswith("apps/mother-desktop/"):
            selected.update({
                "run_desktop": True,
                "run_architecture": True,
                "run_license": True,
            })
            continue

        # Shared scripts with known, bounded impact.
        if path.startswith(("scripts/tests/", "scripts/bots/")) or path.startswith("tests/"):
            selected["run_python_tests"] = True
            continue
        if path in {
            "scripts/classify_ci_scope.py",
            "scripts/validate_pr_gate.py",
        }:
            selected["run_python_tests"] = True
            continue
        if path == "scripts/derive_spki_pin.py":
            selected["run_python_tests"] = True
            continue
        if path == "scripts/validate_architecture_contracts.py":
            selected["run_architecture"] = True
            continue
        if path == "scripts/check_licenses.py":
            selected["run_license"] = True
            continue
        if path in {
            "scripts/validate_design_tokens.py",
            "scripts/verify_wcag_contrast.py",
        }:
            selected["run_design"] = True
            continue
        if path == "scripts/verify_dependency_fingerprints.py":
            selected.update({
                "run_android": True,
                "run_desktop": True,
            })
            continue
        if path == "scripts/run_unit_tests.py":
            selected.update({
                "run_core_lite": True,
                "run_python_tests": True,
            })
            continue
        if path.startswith("scripts/"):
            return _all_checks()

        # Root toolchain manifests are scoped to their consuming platform.
        if (
            path.startswith("gradle/")
            or path in {"gradlew", "gradlew.bat", "gradle.properties"}
            or path.startswith(("build.gradle", "settings.gradle"))
        ):
            selected.update({"run_android": True, "run_license": True})
            continue
        if path in {
            "package.json", "package-lock.json", "Cargo.toml", "Cargo.lock",
        }:
            selected.update({"run_desktop": True, "run_license": True})
            continue
        if path in {
            "pyproject.toml", "requirements.txt", "requirements.lock",
            "setup.py", "setup.cfg", "tox.ini",
        }:
            selected.update({
                "run_core_lite": True,
                "run_license": True,
                "run_python_tests": True,
            })
            continue

        # Any path without an explicit ownership rule gets the full matrix.
        return _all_checks()

    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="PR base commit SHA")
    parser.add_argument("--head", required=True, help="PR head commit SHA")
    parser.add_argument("--output", required=True, type=Path, help="GitHub Actions output file")
    args = parser.parse_args()

    try:
        result = subprocess.run(
            ["git", "diff", "--no-renames", "--name-only", f"{args.base}...{args.head}"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        parser.error(f"could not determine changed paths: {error}")

    paths = result.stdout.splitlines()
    scope = classify_paths(paths)
    with args.output.open("a", encoding="utf-8") as output:
        for name, enabled in scope.items():
            output.write(f"{name}={str(enabled).lower()}\n")
    print(f"Changed paths: {len(paths)}")
    print("Selected checks: " + ", ".join(name for name, enabled in scope.items() if enabled))
    if not any(scope.values()):
        print("No application build/test matrix is required for these documentation-only changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
