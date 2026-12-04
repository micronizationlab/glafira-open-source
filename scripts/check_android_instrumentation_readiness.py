#!/usr/bin/env python3
"""Fail-closed gate for Android emulator instrumentation readiness."""
import json
import sys
from pathlib import Path


def is_ready(data):
    if not isinstance(data, dict) or data.get("status") != "ready":
        return False
    required = data.get("required_features")
    implemented = data.get("implemented_features")
    evidence = data.get("evidence")
    attestation = data.get("owner_attestation")
    if not isinstance(required, list) or not required or not all(isinstance(item, str) and item.strip() for item in required):
        return False
    if not isinstance(implemented, list) or not all(isinstance(item, str) and item.strip() for item in implemented) or not set(required).issubset(set(implemented)):
        return False
    if not isinstance(evidence, list) or not evidence or not all(
        isinstance(item, str) and item.strip() for item in evidence
    ):
        return False
    return isinstance(attestation, str) and bool(attestation.strip())


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "apps/android/instrumentation-readiness.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        data = None
    print("ready=" + ("true" if is_ready(data) else "false"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
