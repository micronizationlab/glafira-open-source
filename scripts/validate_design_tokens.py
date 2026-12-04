#!/usr/bin/env python3
"""Validate GLAFIRA design tokens against the repository's JSON Schema subset and palette contract."""
import json
import re
import sys
from pathlib import Path

REQUIRED = {"color", "typography", "spacing", "radius", "motion", "accessibility"}
SCHEMA_KEYWORDS = {"$schema", "$id", "title", "description", "type", "required", "properties", "additionalProperties", "items", "minItems", "maxItems", "uniqueItems", "minLength", "pattern", "minimum", "maximum", "enum", "const"}
SCHEMA_TYPES = {"object", "array", "string", "number"}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
EXPECTED_PAIRS = {
    "primary text on canvas": ("color.text.primary.value", "color.surface.canvas.value"),
    "secondary text on panel": ("color.text.secondary.value", "color.surface.panel.value"),
    "action text on panel": ("color.brand.action.value", "color.surface.panel.value"),
    "white action label on action": ("color.brand.onAction.value", "color.brand.action.value"),
    "success text on panel": ("color.status.success.value", "color.surface.panel.value"),
    "warning text on panel": ("color.status.warning.value", "color.surface.panel.value"),
    "danger text on panel": ("color.status.danger.value", "color.surface.panel.value"),
    "info text on panel": ("color.status.info.value", "color.surface.panel.value"),
    "offline text on panel": ("color.status.offline.value", "color.surface.panel.value"),
}


def fail(path: str, message: str) -> None:
    raise ValueError(f"{path}: {message}")


def resolve_path(data, dotted_path):
    value = data
    for part in dotted_path.split("."):
        if not isinstance(value, dict) or part not in value:
            fail(dotted_path, "referenced palette token is missing")
        value = value[part]
    return value


def validate_schema_definition(schema, path="$schema"):
    """Reject unsupported or malformed schema keywords instead of silently ignoring them."""
    if not isinstance(schema, dict):
        fail(path, "schema definition must be an object")
    unknown = set(schema) - SCHEMA_KEYWORDS
    if unknown:
        fail(path, f"unsupported JSON Schema keywords: {', '.join(sorted(unknown))}")
    if "type" in schema and schema["type"] not in SCHEMA_TYPES:
        fail(path, f"unsupported schema type: {schema['type']!r}")
    if "required" in schema and (not isinstance(schema["required"], list) or not all(isinstance(x, str) for x in schema["required"])):
        fail(path, "required must be an array of strings")
    if "properties" in schema:
        if not isinstance(schema["properties"], dict):
            fail(path, "properties must be an object")
        for key, child in schema["properties"].items():
            validate_schema_definition(child, f"{path}.properties.{key}")
    if "items" in schema:
        validate_schema_definition(schema["items"], f"{path}.items")
    if "additionalProperties" in schema and not isinstance(schema["additionalProperties"], bool):
        validate_schema_definition(schema["additionalProperties"], f"{path}.additionalProperties")
    if "enum" in schema and (not isinstance(schema["enum"], list) or not schema["enum"]):
        fail(path, "enum must be a non-empty array")


def validate_schema(instance, schema, path="$"):
    """Validate the JSON Schema keywords used by tokens.schema.json (draft 2020-12 subset)."""
    if not isinstance(schema, dict):
        fail(path, "schema node must be an object")
    expected_type = schema.get("type")
    type_checks = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    }
    if expected_type in type_checks and not type_checks[expected_type](instance):
        fail(path, f"expected {expected_type}")
    if "const" in schema and instance != schema["const"]:
        fail(path, f"must equal {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        fail(path, f"must be one of {schema['enum']!r}")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                fail(path, f"missing required property {key!r}")
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                validate_schema(value, properties[key], f"{path}.{key}")
            elif schema.get("additionalProperties") is False:
                fail(path, f"unexpected property {key!r}")
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            fail(path, f"must contain at least {schema['minItems']} items")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            fail(path, f"must contain at most {schema['maxItems']} items")
        if schema.get("uniqueItems") and len({json.dumps(v, sort_keys=True) for v in instance}) != len(instance):
            fail(path, "items must be unique")
        if "items" in schema:
            for index, value in enumerate(instance):
                validate_schema(value, schema["items"], f"{path}[{index}]")
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            fail(path, f"must contain at least {schema['minLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            fail(path, f"does not match pattern {schema['pattern']!r}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if instance < schema.get("minimum", float("-inf")):
            fail(path, f"must be >= {schema['minimum']}")
        if instance > schema.get("maximum", float("inf")):
            fail(path, f"must be <= {schema['maximum']}")


def validate_palette_bindings(data):
    pairs = data["accessibility"]["contrastPairs"]
    actual_names = [pair.get("name") for pair in pairs]
    expected_names = list(EXPECTED_PAIRS)
    if len(actual_names) != len(expected_names) or set(actual_names) != set(expected_names):
        missing = sorted(set(expected_names) - set(actual_names))
        extra = sorted(set(actual_names) - set(expected_names))
        fail("accessibility.contrastPairs", f"required pair set mismatch; missing={missing}, extra={extra}")
    for pair in pairs:
        name = pair["name"]
        foreground_path, background_path = EXPECTED_PAIRS[name]
        expected_foreground = resolve_path(data, foreground_path)
        expected_background = resolve_path(data, background_path)
        if pair["foreground"] != expected_foreground:
            fail(name, f"foreground is stale; expected {expected_foreground} from {foreground_path}")
        if pair["background"] != expected_background:
            fail(name, f"background is stale; expected {expected_background} from {background_path}")


def main() -> int:
    token_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("docs/design/tokens.json")
    schema_path = token_path.with_name("tokens.schema.json")
    try:
        data = json.loads(token_path.read_text(encoding="utf-8"))
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        validate_schema_definition(schema)
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            fail("$schema", "must declare JSON Schema draft 2020-12")
        validate_schema(data, schema)
        validate_palette_bindings(data)
        missing = REQUIRED - set(data)
        if missing:
            fail("$", f"missing top-level sections: {', '.join(sorted(missing))}")
        print(f"PASS: {token_path} conforms to {schema_path}; all {len(EXPECTED_PAIRS)} required contrast fixtures match palette tokens.")
        return 0
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
