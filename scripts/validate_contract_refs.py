#!/usr/bin/env python3
"""Allow only repository-local, existing $ref targets in contract documents."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"
REF = re.compile(r"""\$ref\s*["']?\s*:\s*["']([^"'\s]+)["']|["']\$ref["']\s*:\s*["']([^"']+)["']""")

def main() -> int:
    errors = []
    for path in sorted([*CONTRACTS.rglob("*.yaml"), *CONTRACTS.rglob("*.yml"), *CONTRACTS.rglob("*.json")]):
        text = path.read_text(encoding="utf-8")
        for match in REF.finditer(text):
            value = match.group(1) or match.group(2)
            target = value.split("#", 1)[0]
            if not target:
                continue
            if "://" in target or target.startswith(("//", "/", "\\")):
                errors.append(f"{path.relative_to(ROOT)}: remote/absolute $ref is forbidden: {value}")
                continue
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(CONTRACTS.resolve())
            except ValueError:
                errors.append(f"{path.relative_to(ROOT)}: $ref escapes contracts/: {value}")
                continue
            if not resolved.is_file():
                errors.append(f"{path.relative_to(ROOT)}: missing local $ref target: {value}")
    if errors:
        print("Contract reference validation FAILED:", file=sys.stderr)
        print("\n".join(f"- {item}" for item in errors), file=sys.stderr)
        return 1
    print("Contract references valid: all external file refs are local, in-tree and present.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
