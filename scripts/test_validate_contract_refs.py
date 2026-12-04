import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from validate_contract_refs import validate_contracts, validate_ref


class ContractReferenceValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.contracts = self.root / "contracts"
        self.contracts.mkdir()
        (self.contracts / "schemas").mkdir()
        (self.contracts / "schemas" / "task.json").write_text(
            json.dumps({"type": "object"}), encoding="utf-8"
        )

    def tearDown(self):
        self.temp.cleanup()

    def write_yaml(self, text):
        (self.contracts / "openapi.yaml").write_text(text, encoding="utf-8")

    def test_unquoted_yaml_local_reference_is_checked(self):
        self.write_yaml("components:\n  schemas:\n    Task:\n      $ref: ./schemas/task.json\n")
        self.assertEqual(validate_contracts(self.root), [])

    def test_missing_unquoted_yaml_reference_fails(self):
        self.write_yaml("schema:\n  $ref: ./schemas/missing.json\n")
        errors = validate_contracts(self.root)
        self.assertTrue(any("missing local $ref target" in item for item in errors))

    def test_remote_reference_fails(self):
        self.write_yaml("schema:\n  $ref: https://example.invalid/schema.json\n")
        errors = validate_contracts(self.root)
        self.assertTrue(any("remote $ref is forbidden" in item for item in errors))

    def test_parent_traversal_fails(self):
        self.write_yaml("schema:\n  $ref: ../outside.json\n")
        errors = validate_contracts(self.root)
        self.assertTrue(any("escapes contracts/" in item for item in errors))

    def test_json_reference_is_checked(self):
        (self.contracts / "schema.json").write_text(
            json.dumps({"$ref": "./schemas/missing.json"}), encoding="utf-8"
        )
        errors = validate_contracts(self.root)
        self.assertTrue(any("missing local $ref target" in item for item in errors))

    def test_internal_pointer_is_allowed(self):
        self.write_yaml("schema:\n  $ref: '#/components/schemas/Task'\n")
        self.assertEqual(validate_contracts(self.root), [])


if __name__ == "__main__":
    unittest.main()
