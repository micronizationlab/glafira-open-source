#!/usr/bin/env python3
"""Validate GLAFIRA tokens against the repository's fail-closed JSON Schema subset and palette contract."""
import json
import math
import re
import sys
from pathlib import Path

REQUIRED = {"$schema", "$description", "color", "typography", "spacing", "radius", "motion", "accessibility"}
SCHEMA_KEYWORDS = {
    "$schema", "$id", "title", "description", "type", "required", "properties",
    "additionalProperties", "items", "minItems", "maxItems", "uniqueItems",
    "minLength", "pattern", "minimum", "maximum", "enum", "const",
}
SCHEMA_TYPES = {"object", "array", "string", "number"}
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
    "focus indicator on panel": ("color.focus.value", "color.surface.panel.value"),
    "focus indicator on canvas": ("color.focus.value", "color.surface.canvas.value"),
}
MINIMUM_RATIOS = {name: 4.5 for name in EXPECTED_PAIRS}
MINIMUM_RATIOS.update({
    "focus indicator on panel": 3.0,
    "focus indicator on canvas": 3.0,
})


def fail(path: str, message: str) -> None:
    raise ValueError(f"{path}: {message}")


def is_finite_number(value):
    """JSON integers are finite without float conversion; floats must be finite."""
    return (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and math.isfinite(value))


def is_json_equal(left, right):
    """Compare JSON values, distinguishing booleans from numbers but equating 1 and 1.0."""
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left is right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(is_json_equal(a, b) for a, b in zip(left, right))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(is_json_equal(left[key], right[key]) for key in left)
    return left == right


def has_duplicate_json_values(values):
    return any(is_json_equal(values[i], values[j]) for i in range(len(values)) for j in range(i + 1, len(values)))


def reject_nonstandard_constant(value):
    fail("$", f"non-standard JSON numeric constant {value!r} is not permitted")


def resolve_path(data, dotted_path):
    value = data
    for part in dotted_path.split("."):
        if not isinstance(value, dict) or part not in value:
            fail(dotted_path, "referenced palette token is missing")
        value = value[part]
    return value


def validate_schema_definition(schema, path="$schema"):
    """Validate the exact JSON Schema keyword subset implemented below."""
    if not isinstance(schema, dict):
        fail(path, "schema definition must be an object")
    unknown = set(schema) - SCHEMA_KEYWORDS
    if unknown:
        fail(path, f"unsupported JSON Schema keywords: {', '.join(sorted(unknown))}")
    if "type" in schema and schema["type"] not in SCHEMA_TYPES:
        fail(path, f"unsupported schema type: {schema['type']!r}")
    if "required" in schema:
        required = schema["required"]
        if not isinstance(required, list) or not all(isinstance(x, str) for x in required):
            fail(path, "required must be an array of strings")
        if len(required) != len(set(required)):
            fail(path, "required property names must be unique")
    if "properties" in schema:
        if not isinstance(schema["properties"], dict):
            fail(path, "properties must be an object")
        for key, child in schema["properties"].items():
            validate_schema_definition(child, f"{path}.properties.{key}")
    if "items" in schema:
        validate_schema_definition(schema["items"], f"{path}.items")
    if "additionalProperties" in schema and not isinstance(schema["additionalProperties"], bool):
        fail(path, "schema-valued additionalProperties is unsupported; use true or false")
    for keyword in ("minItems", "maxItems", "minLength"):
        if keyword in schema:
            value = schema[keyword]
            if isinstance(value, bool) or not is_finite_number(value) or value < 0 or int(value) != value:
                fail(path, f"{keyword} must be a nonnegative integer")
    if "minItems" in schema and "maxItems" in schema and schema["minItems"] > schema["maxItems"]:
        fail(path, "minItems cannot exceed maxItems")
    if "uniqueItems" in schema and not isinstance(schema["uniqueItems"], bool):
        fail(path, "uniqueItems must be a boolean")
    if "pattern" in schema:
        if not isinstance(schema["pattern"], str):
            fail(path, "pattern must be a string")
        try:
            re.compile(schema["pattern"])
        except re.error as exc:
            fail(path, f"invalid pattern: {exc}")
    for keyword in ("minimum", "maximum"):
        if keyword in schema:
            value = schema[keyword]
            if isinstance(value, bool) or not is_finite_number(value):
                fail(path, f"{keyword} must be a finite number")
    if "minimum" in schema and "maximum" in schema and schema["minimum"] > schema["maximum"]:
        fail(path, "minimum cannot exceed maximum")
    if "enum" in schema and (not isinstance(schema["enum"], list) or not schema["enum"]):
        fail(path, "enum must be a non-empty array")


def validate_schema(instance, schema, path="$"):
    """Apply the supported JSON Schema subset; unsupported keywords fail during preflight."""
    if not isinstance(schema, dict):
        fail(path, "schema node must be an object")
    expected_type = schema.get("type")
    type_checks = {
        "object": lambda value: isinstance(value, dict),
        "array": lambda value: isinstance(value, list),
        "string": lambda value: isinstance(value, str),
        "number": lambda value: is_finite_number(value),
    }
    if expected_type in type_checks and not type_checks[expected_type](instance):
        fail(path, f"expected {expected_type}")
    if "const" in schema and not is_json_equal(instance, schema["const"]):
        fail(path, f"must equal {schema['const']!r}")
    if "enum" in schema and not any(is_json_equal(instance, option) for option in schema["enum"]):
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
        if schema.get("uniqueItems") and has_duplicate_json_values(instance):
            fail(path, "items must be unique")
        if "items" in schema:
            for index, value in enumerate(instance):
                validate_schema(value, schema["items"], f"{path}[{index}]")
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            fail(path, f"must contain at least {schema['minLength']} characters")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            fail(path, f"does not match pattern {schema['pattern']!r}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if not is_finite_number(instance):
            fail(path, "number must be finite")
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
        minimum_ratio = MINIMUM_RATIOS[name]
        if pair["minRatio"] < minimum_ratio:
            fail(name, f"minimum ratio must be at least {minimum_ratio} for this text or non-text contrast pair")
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
        data = json.loads(token_path.read_text(encoding="utf-8"), parse_constant=reject_nonstandard_constant)
        schema = json.loads(schema_path.read_text(encoding="utf-8"), parse_constant=reject_nonstandard_constant)
        validate_schema_definition(schema)
        if schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema":
            fail("$schema", "must declare JSON Schema draft 2020-12")
        if schema.get("type") != "object" or not isinstance(schema.get("properties"), dict):
            fail("$schema", "root schema must define an object and its properties")
        if not isinstance(data, dict):
            fail("$", "token document root must be an object")
        if data.get("$schema") != "./tokens.schema.json":
            fail("$.$schema", "must reference the local ./tokens.schema.json contract")
        validate_schema(data, schema)
        validate_palette_bindings(data)
        missing = REQUIRED - set(data)
        if missing:
            fail("$", f"missing top-level sections: {', '.join(sorted(missing))}")
        print(f"PASS: {token_path} conforms to the supported schema contract in {schema_path}; all {len(EXPECTED_PAIRS)} required contrast fixtures match palette tokens.")
        return 0
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
