#!/usr/bin/env python3
"""Validate declared WCAG contrast pairs in the GLAFIRA token source."""
import argparse
import json
import re
import sys
from pathlib import Path

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def channel(value: int) -> float:
    c = value / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(color: str) -> float:
    if not isinstance(color, str) or not HEX.fullmatch(color):
        raise ValueError(f"invalid sRGB hex color: {color!r}")
    rgb = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(foreground: str, background: str) -> float:
    a, b = luminance(foreground), luminance(background)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tokens", type=Path)
    parser.add_argument("--require-pairs", action="store_true",
                        help="fail when no contrast pairs have been declared")
    args = parser.parse_args()

    try:
        data = json.loads(args.tokens.read_text(encoding="utf-8"))
        pairs = data["accessibility"]["contrastPairs"]
        if not isinstance(pairs, list):
            raise ValueError("accessibility.contrastPairs must be an array")
        if not pairs:
            print("INFO: no contrast pairs declared; this is not an accessibility pass.")
            return 1 if args.require_pairs else 0

        failed = False
        seen = set()
        for index, pair in enumerate(pairs, start=1):
            name = pair.get("name", f"pair-{index}")
            if name in seen:
                raise ValueError(f"duplicate contrast pair name: {name}")
            seen.add(name)
            minimum = pair.get("minRatio")
            if not isinstance(minimum, (int, float)) or not 1 <= minimum <= 21:
                raise ValueError(f"{name}: minRatio must be between 1 and 21")
            actual = contrast(pair.get("foreground"), pair.get("background"))
            status = "PASS" if actual + 1e-9 >= minimum else "FAIL"
            print(f"{status}: {name}: {actual:.2f}:1 (required {minimum:.2f}:1)")
            failed |= status == "FAIL"
        return 1 if failed else 0
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
