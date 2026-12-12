#!/usr/bin/env python3
"""Fail closed unless the Kotlin Android plugin bypass is active in Gradle settings."""
from __future__ import annotations
import argparse, re, sys
from pathlib import Path

def _strip_comments(content: str) -> str:
    output, i, quote = [], 0, None
    while i < len(content):
        ch = content[i]
        if quote:
            output.append(ch)
            if ch == "\\" and i + 1 < len(content):
                i += 1
                output.append(content[i])
            elif ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            output.append(ch)
            i += 1
            continue
        if content.startswith("//", i):
            while i < len(content) and content[i] != "\n":
                output.append(" ")
                i += 1
            continue
        if content.startswith("/*", i):
            output.extend((" ", " "))
            i += 2
            while i < len(content) and not content.startswith("*/", i):
                output.append("\n" if content[i] == "\n" else " ")
                i += 1
            if i < len(content):
                output.extend((" ", " "))
                i += 2
            continue
        output.append(ch)
        i += 1
    return "".join(output)

def _block_after(pattern: str, content: str, description: str) -> str:
    match = re.search(pattern, content)
    if not match:
        raise ValueError(f"missing {description} block")
    opening = content.find("{", match.start(), match.end())
    depth, quote, i = 0, None, opening
    while i < len(content):
        ch = content[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return content[opening + 1:i]
        i += 1
    raise ValueError(f"unterminated {description} block")

def verify_settings_text(content: str) -> None:
    active = _strip_comments(content)
    pm = _block_after(r"\bpluginManagement\s*\{", active, "pluginManagement")
    resolution = _block_after(r"\bresolutionStrategy\s*\{", pm, "resolutionStrategy")
    each_plugin = _block_after(r"\beachPlugin\s*\{", resolution, "eachPlugin")
    kotlin_rule = _block_after(
        r'\bif\s*\(\s*requested\.id\.id\s*==\s*"org\.jetbrains\.kotlin\.android"\s*\)\s*\{',
        each_plugin, "Kotlin Android plugin rule"
    )
    required = r'useModule\(\s*"org\.jetbrains\.kotlin:kotlin-gradle-plugin:\$\{requested\.version\}"\s*\)'
    if not re.search(required, kotlin_rule):
        raise ValueError(
            "Kotlin Android plugin rule must use the version-preserving "
            'useModule("org.jetbrains.kotlin:kotlin-gradle-plugin:<requested.version>") mapping'
        )

def verify_settings(path: Path | str) -> None:
    p = Path(path)
    if not p.is_file():
        raise ValueError(f"Gradle settings file is missing: {p}")
    verify_settings_text(p.read_text(encoding="utf-8"))

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", required=True, help="Path to apps/android/settings.gradle")
    args = parser.parse_args()
    try:
        verify_settings(args.settings)
    except (OSError, ValueError) as error:
        print(f"ANDROID PLUGIN RESOLUTION ERROR: {error}", file=sys.stderr)
        return 1
    print("Verified direct Kotlin Android plugin module resolution.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
