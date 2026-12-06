#!/usr/bin/env python3
"""Allow only repository-local, existing $ref targets in contract documents."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]


def iter_refs(value):
    """Yield every string-valued $ref in a parsed YAML/JSON document."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "$ref" and isinstance(child, str):
                yield child
            yield from iter_refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from iter_refs(child)


def validate_ref(value: str, source: Path, contracts_root: Path) -> str | None:
    """Return an error for an unsafe/missing reference, otherwise None."""
    try:
        parsed = urlsplit(value.strip())
    except ValueError as exc:
        return f"invalid $ref {value!r}: {exc}"

    if parsed.scheme or parsed.netloc or value.strip().startswith(("//", "\\\\")):
        return f"remote $ref is forbidden: {value}"
    if parsed.query:
        return f"$ref query strings are forbidden: {value}"

    target_text = unquote(parsed.path)
    if not target_text:  # JSON Pointer into the current document, e.g. #/components
        return None
    if target_text.startswith(("/", "\\\\")) or "\\\\" in target_text:
        return f"absolute or platform-specific $ref is forbidden: {value}"

    target = (source.parent / target_text).resolve()
    try:
        target.relative_to(contracts_root.resolve())
    except ValueError:
        return f"$ref escapes contracts/: {value}"
    if not target.is_file():
        return f"missing local $ref target: {value}"
    return None



def validate_mutating_idempotency(document, source: Path, contracts_root: Path) -> list[str]:
    """Require a mandatory Idempotency-Key header for every mutating v2 operation."""
    try:
        relative = source.relative_to(contracts_root)
    except ValueError:
        return []
    if not relative.parts or relative.parts[0] != "v2" or not isinstance(document, dict):
        return []
    errors = []
    path_items = document.get("paths", {})
    if not isinstance(path_items, dict):
        return ["v2 OpenAPI paths must be an object"]
    component_parameters = document.get("components", {}).get("parameters", {})
    for route, path_item in path_items.items():
        if not isinstance(path_item, dict):
            continue
        for method in ("post", "put", "patch", "delete"):
            operation = path_item.get(method)
            if not isinstance(operation, dict):
                continue
            all_parameters = list(path_item.get("parameters", [])) + list(operation.get("parameters", []))
            valid = False
            for parameter in all_parameters:
                if not isinstance(parameter, dict):
                    continue
                if parameter.get("$ref") == "#/components/parameters/IdempotencyKey":
                    definition = component_parameters.get("IdempotencyKey", {})
                    valid = definition.get("name") == "Idempotency-Key" and definition.get("in") == "header" and definition.get("required") is True
                elif parameter.get("name") == "Idempotency-Key" and parameter.get("in") == "header" and parameter.get("required") is True:
                    valid = True
            if not valid:
                errors.append(f"{relative}: {method.upper()} {route} must require Idempotency-Key header")
    return errors



def validate_contracts(root: Path = ROOT) -> list[str]:
    contracts_root = root / "contracts"
    errors: list[str] = []
    if not contracts_root.is_dir():
        return ["contracts/ directory is missing"]

    paths = sorted(
        path for path in contracts_root.rglob("*")
        if path.suffix.lower() in {".yaml", ".yml", ".json"} and path.is_file()
    )
    for path in paths:
        try:
            if path.suffix.lower() == ".json":
                documents = [json.loads(path.read_text(encoding="utf-8"))]
            else:
                documents = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
        except (OSError, UnicodeError, json.JSONDecodeError, yaml.YAMLError) as exc:
            errors.append(f"{path.relative_to(root)}: cannot parse contract document: {exc}")
            continue

        for document in documents:
            for ref in iter_refs(document):
                error = validate_ref(ref, path, contracts_root)
                if error:
                    errors.append(f"{path.relative_to(root)}: {error}")
            errors.extend(
                f"{path.relative_to(root)}: {error}"
                for error in validate_mutating_idempotency(document, path, contracts_root)
            )
    return errors


def main() -> int:
    errors = validate_contracts()
    if errors:
        print("Contract reference validation FAILED:", file=sys.stderr)
        print("\n".join(f"- {item}" for item in errors), file=sys.stderr)
        return 1
    print("Contract references valid: parsed YAML/JSON refs are local, in-tree and present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
