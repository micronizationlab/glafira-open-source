"""Regression tests for the design token schema and palette contract."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts" / "validate_design_tokens.py"
TOKENS = ROOT / "docs" / "design" / "tokens.json"
SCHEMA_PATH = ROOT / "docs" / "design" / "tokens.schema.json"


class DesignTokenValidationTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(TOKENS.read_text(encoding="utf-8"))

    def run_validator(self, data, schema=None):
        with tempfile.TemporaryDirectory() as directory:
            token_path = Path(directory) / "tokens.json"
            schema_path = Path(directory) / "tokens.schema.json"
            token_path.write_text(json.dumps(data), encoding="utf-8")
            schema_content = schema if schema is not None else SCHEMA_PATH.read_text(encoding="utf-8")
            schema_path.write_text(schema_content, encoding="utf-8")
            return subprocess.run([sys.executable, str(VALIDATOR), str(token_path)], capture_output=True, text=True, timeout=10)

    def schema_copy(self):
        return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    def test_approved_tokens_pass(self):
        result = self.run_validator(self.data)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_schema_reference_must_resolve_to_local_contract(self):
        data = copy.deepcopy(self.data)
        data["$schema"] = "https://example.invalid/remote-schema.json"
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must reference the local ./tokens.schema.json contract", result.stderr)

    def test_empty_pairs_fail(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"] = []
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_missing_offline_pair_fails_without_shortening_array(self):
        data = copy.deepcopy(self.data)
        pairs = data["accessibility"]["contrastPairs"]
        missing = next(p for p in pairs if p["name"] == "offline text on panel")
        missing["name"] = "primary text on canvas"
        missing["minRatio"] = 15.27
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("required pair set mismatch", result.stderr)

    def test_duplicate_pair_names_fail_even_when_entries_are_distinct(self):
        data = copy.deepcopy(self.data)
        pairs = data["accessibility"]["contrastPairs"]
        pairs[-1]["name"] = pairs[0]["name"]
        pairs[-1]["minRatio"] = 4.75
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("required pair set mismatch", result.stderr)

    def test_stale_foreground_fixture_fails(self):
        data = copy.deepcopy(self.data)
        data["color"]["status"]["warning"]["value"] = "#FFFFFF"
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_stale_background_fixture_fails(self):
        data = copy.deepcopy(self.data)
        data["color"]["surface"]["panel"]["value"] = "#F0F0F0"
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_every_contrast_pair_background_is_palette_bound(self):
        for original in self.data["accessibility"]["contrastPairs"]:
            with self.subTest(pair=original["name"]):
                data = copy.deepcopy(self.data)
                pair = next(p for p in data["accessibility"]["contrastPairs"] if p["name"] == original["name"])
                pair["background"] = "#000000" if pair["background"] != "#000000" else "#FFFFFF"
                result = self.run_validator(data)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("background is stale", result.stderr)

    def test_every_contrast_pair_foreground_is_palette_bound(self):
        for original in self.data["accessibility"]["contrastPairs"]:
            with self.subTest(pair=original["name"]):
                data = copy.deepcopy(self.data)
                pair = next(p for p in data["accessibility"]["contrastPairs"] if p["name"] == original["name"])
                pair["foreground"] = "#000000" if pair["foreground"] != "#000000" else "#FFFFFF"
                result = self.run_validator(data)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("foreground is stale", result.stderr)

    def test_extra_pair_fails(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"].append(copy.deepcopy(data["accessibility"]["contrastPairs"][0]))
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_invalid_pair_schema_fails(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"][0]["minRatio"] = 99
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_text_pair_requires_four_point_five_minimum(self):
        data = copy.deepcopy(self.data)
        pair = next(p for p in data["accessibility"]["contrastPairs"] if p["name"] == "primary text on canvas")
        pair["minRatio"] = 4.49
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("minimum ratio must be at least 4.5", result.stderr)

    def test_focus_pair_requires_three_point_zero_minimum(self):
        data = copy.deepcopy(self.data)
        pair = next(p for p in data["accessibility"]["contrastPairs"] if p["name"] == "focus indicator on panel")
        pair["minRatio"] = 2.99
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_missing_required_brand_token_fails(self):
        data = copy.deepcopy(self.data)
        del data["color"]["brand"]["primary"]
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing required property 'primary'", result.stderr)

    def test_malformed_status_token_fails(self):
        data = copy.deepcopy(self.data)
        data["color"]["status"]["warning"]["type"] = "dimension"
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_nan_contrast_threshold_fails(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"][0]["minRatio"] = float("nan")
        result = self.run_validator(data)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-standard JSON numeric constant", result.stderr)

    def test_trailing_newline_in_hex_value_fails(self):
        data = copy.deepcopy(self.data)
        malformed = "#182019\n"
        data["color"]["text"]["primary"]["value"] = malformed
        data["accessibility"]["contrastPairs"][0]["foreground"] = malformed
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_prefix_newline_before_color_or_dimension_fails(self):
        mutations = [
            (("color", "brand", "primary", "value"), "junk\n#78B83A"),
            (("spacing", "base", "value"), "junk\n4px"),
        ]
        for path, malformed in mutations:
            with self.subTest(path=path):
                data = copy.deepcopy(self.data)
                target = data
                for part in path[:-1]:
                    target = target[part]
                target[path[-1]] = malformed
                result = self.run_validator(data)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("does not match pattern", result.stderr)

    def test_unanchored_schema_pattern_uses_search_semantics(self):
        schema = self.schema_copy()
        schema["properties"]["motion"]["properties"]["principle"]["properties"]["value"]["pattern"] = "state"
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unsupported_schema_keyword_fails_closed(self):
        schema = self.schema_copy()
        schema["patternProperties"] = {}
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported JSON Schema keywords", result.stderr)

    def test_schema_valued_additional_properties_is_rejected(self):
        schema = self.schema_copy()
        schema["properties"]["color"]["additionalProperties"] = {"type": "string"}
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("schema-valued additionalProperties is unsupported", result.stderr)

    def test_negative_min_items_is_rejected(self):
        schema = self.schema_copy()
        schema["properties"]["accessibility"]["properties"]["contrastPairs"]["minItems"] = -1
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("minItems must be a nonnegative integer", result.stderr)

    def test_boolean_numeric_schema_bound_is_rejected(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"][0]["minRatio"] = 1
        schema = self.schema_copy()
        schema["properties"]["accessibility"]["properties"]["contrastPairs"]["items"]["properties"]["minRatio"]["minimum"] = True
        result = self.run_validator(data, json.dumps(schema))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("minimum must be a finite number", result.stderr)
 
    def test_non_object_token_roots_fail_without_traceback(self):
        for root in ([], None, "tokens", 7):
            with self.subTest(root=root):
                result = self.run_validator(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("token document root must be an object", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_large_integer_schema_bounds_do_not_overflow(self):
        schema = self.schema_copy()
        schema["properties"]["accessibility"]["properties"]["contrastPairs"]["minItems"] = 10 ** 400
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)

    def test_integer_valued_float_schema_constraints_are_accepted(self):
        schema = self.schema_copy()
        pairs = schema["properties"]["accessibility"]["properties"]["contrastPairs"]
        pairs["minItems"] = 11.0
        pairs["maxItems"] = 11.0
        pairs["items"]["properties"]["name"]["minLength"] = 1.0
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fractional_schema_integer_constraints_are_rejected(self):
        schema = self.schema_copy()
        schema["properties"]["accessibility"]["properties"]["contrastPairs"]["minItems"] = 1.5
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("minItems must be a nonnegative integer", result.stderr)

    def test_const_and_enum_distinguish_booleans_from_numbers(self):
        for keyword in ("const", "enum"):
            with self.subTest(keyword=keyword):
                schema = {"type": "object", "properties": {"value": {keyword: True}}}
                if keyword == "enum":
                    schema["properties"]["value"][keyword] = [True]
                data = {"value": 1}
                with tempfile.TemporaryDirectory() as directory:
                    token_path = Path(directory) / "tokens.json"
                    schema_path = Path(directory) / "tokens.schema.json"
                    token_path.write_text(json.dumps(data), encoding="utf-8")
                    schema_path.write_text(json.dumps(schema), encoding="utf-8")
                    # Exercise the schema equality helper through a minimal direct import.
                    import importlib.util
                    spec = importlib.util.spec_from_file_location("validator", VALIDATOR)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    self.assertFalse(module.is_json_equal(1, True))
                    self.assertTrue(module.is_json_equal(1, 1.0))
                    with self.assertRaises(ValueError):
                        module.validate_schema(1, {keyword: True} if keyword == "const" else {keyword: [True]})

    def test_unique_items_uses_recursive_json_equality(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("validator", VALIDATOR)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(module.has_duplicate_json_values([1, 1.0]))
        self.assertTrue(module.has_duplicate_json_values([{"nested": [1]}, {"nested": [1.0]}]))
        self.assertFalse(module.has_duplicate_json_values([True, 1]))


if __name__ == "__main__":
    unittest.main()
