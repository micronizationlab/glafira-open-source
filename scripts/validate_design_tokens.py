#!/usr/bin/env python3
"""Validate the token source structure without approving token values."""
import json
import sys
from pathlib import Path

REQUIRED = {"color", "typography", "spacing", "radius", "motion", "accessibility"}


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/design/tokens.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = REQUIRED - set(data)
        if missing:
            raise ValueError(f"missing top-level sections: {', '.join(sorted(missing))}")
        if not isinstance(data["accessibility"].get("contrastPairs"), list):
            raise ValueError("accessibility.contrastPairs must be an array")
        print("PASS: token scaffold is valid JSON and has the required top-level sections.")
        print("NOTE: structural validation does not approve colors, typography, or accessibility.")
        return 0
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
