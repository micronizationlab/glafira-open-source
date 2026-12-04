#!/usr/bin/env python3
"""Validate every standalone contract JSON Schema against Draft 2020-12."""
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "contracts" / "v1" / "jsonschema"


def main() -> int:
    files = sorted(SCHEMAS.glob("*.json"))
    if not files:
        print(f"No JSON Schemas found in {SCHEMAS}", file=sys.stderr)
        return 1

    errors = []
    for path in files:
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
        except (OSError, UnicodeError, json.JSONDecodeError, Exception) as exc:
            errors.append(f"{path.relative_to(ROOT)}: {exc}")

    if errors:
        print("JSON Schema validation FAILED:", file=sys.stderr)
        print("\n".join(f"- {item}" for item in errors), file=sys.stderr)
        return 1

    print(f"Validated {len(files)} JSON Schema(s) against Draft 2020-12.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
