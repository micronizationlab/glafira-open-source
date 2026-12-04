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


class DesignTokenValidationTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(TOKENS.read_text(encoding="utf-8"))

    def run_validator(self, data, schema=None):
        with tempfile.TemporaryDirectory() as directory:
            token_path = Path(directory) / "tokens.json"
            schema_path = Path(directory) / "tokens.schema.json"
            token_path.write_text(json.dumps(data), encoding="utf-8")
            schema_content = schema if schema is not None else (ROOT / "docs" / "design" / "tokens.schema.json").read_text(encoding="utf-8")
            schema_path.write_text(schema_content, encoding="utf-8")
            return subprocess.run([sys.executable, str(VALIDATOR), str(token_path)], capture_output=True, text=True)

    def test_approved_tokens_pass(self):
        result = self.run_validator(self.data)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_pairs_fail(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"] = []
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_missing_offline_pair_fails(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"] = [p for p in data["accessibility"]["contrastPairs"] if p["name"] != "offline text on panel"]
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_duplicate_pair_fails(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"][-1] = copy.deepcopy(data["accessibility"]["contrastPairs"][0])
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_stale_foreground_fixture_fails(self):
        data = copy.deepcopy(self.data)
        data["color"]["status"]["warning"]["value"] = "#FFFFFF"
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_stale_background_fixture_fails(self):
        data = copy.deepcopy(self.data)
        data["color"]["surface"]["panel"]["value"] = "#F0F0F0"
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_extra_pair_fails(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"].append(copy.deepcopy(data["accessibility"]["contrastPairs"][0]))
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_invalid_pair_schema_fails(self):
        data = copy.deepcopy(self.data)
        data["accessibility"]["contrastPairs"][0]["minRatio"] = 99
        self.assertNotEqual(self.run_validator(data).returncode, 0)

    def test_unsupported_schema_keyword_fails_closed(self):
        schema = json.loads((ROOT / "docs" / "design" / "tokens.schema.json").read_text(encoding="utf-8"))
        schema["patternProperties"] = {}
        result = self.run_validator(self.data, json.dumps(schema))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unsupported JSON Schema keywords", result.stderr)


if __name__ == "__main__":
    unittest.main()
