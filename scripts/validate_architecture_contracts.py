#!/usr/bin/env python3
"""Validate canonical GLAFIRA product and workstream architecture documentation."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = [
    "docs/architecture/PRODUCT_TOPOLOGY.md",
    "docs/architecture/CROSS_PRODUCT_CONTRACTS.md",
    "docs/architecture/AGENT_SECURITY_LIFECYCLE.md",
    "docs/architecture/BACKUP_RESTORE_VERIFICATION.md",
    "docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md",
]
PRODUCTS = [
    "GLAFIRA Mobile",
    "GLAFIRA Desktop",
    "GLAFIRA Mother",
    "GLAFIRA Mother Console",
    "GLAFIRA Agent",
]
REQUIRED_REFERENCES = {
    "MASTER_ARCHITECTURE.md": "docs/architecture/PRODUCT_TOPOLOGY.md",
    "MASTER_ROADMAP.md": "docs/architecture/PRODUCT_TOPOLOGY.md",
    "SUBPROJECTS.md": "docs/architecture/PRODUCT_TOPOLOGY.md",
    "docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md": "PRODUCT_TOPOLOGY.md",
    "docs/architecture/REPOSITORY_LAYOUT.md": "PRODUCT_TOPOLOGY.md",
}
REQUIRED_BOUNDARIES = {
    "docs/architecture/CROSS_PRODUCT_CONTRACTS.md": [
        "WS01 AI Core", "WS04 Workflow", "WS14 Internal Kadrovik",
        "WS03 Memory", "WS07 Device Bridge", "WS08 Data & Backup",
    ],
    "docs/architecture/AGENT_SECURITY_LIFECYCLE.md": [
        "Enrollment", "Isolation", "Revocation", "Update and uninstall",
    ],
    "docs/architecture/BACKUP_RESTORE_VERIFICATION.md": [
        "Restore protocol", "Required test scenarios", "integrity",
    ],
    "docs/architecture/PERFORMANCE_BENCHMARK_PLAN.md": [
        "Cold launch", "Peak and steady-state RSS", "battery drain",
        "p50", "p95", "raw machine-readable results",
    ],
}

def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")

def main() -> int:
    errors = []
    for path in REQUIRED_FILES:
        if not (ROOT / path).is_file():
            errors.append(f"missing required architecture document: {path}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1

    topology = read("docs/architecture/PRODUCT_TOPOLOGY.md")
    for product in PRODUCTS:
        if product not in topology:
            errors.append(f"canonical topology missing product: {product}")
    for path, reference in REQUIRED_REFERENCES.items():
        if reference not in read(path):
            errors.append(f"{path} does not reference canonical topology ({reference})")
    for path, phrases in REQUIRED_BOUNDARIES.items():
        content = read(path)
        for phrase in phrases:
            if phrase.casefold() not in content.casefold():
                errors.append(f"{path} missing required boundary/evidence phrase: {phrase}")

    contracts = read("docs/architecture/CROSS_PRODUCT_CONTRACTS.md")
    if "does not own durable task status" not in contracts:
        errors.append("WS01/WS04/WS14 task ownership boundary is not explicit")
    if "does not own network synchronization protocol" not in contracts:
        errors.append("WS03/WS07/WS08 memory/sync/backup boundary is not explicit")

    if errors:
        print("Architecture contract validation FAILED:")
        print("\n".join(f"- {item}" for item in errors))
        return 1
    print("Architecture contract validation passed: five product groups, canonical links, WS boundaries and evidence plans are present.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
