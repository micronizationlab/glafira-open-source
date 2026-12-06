import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from validate_contract_refs import validate_contracts, validate_mutating_idempotency, validate_ref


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

    def test_v2_mutation_requires_idempotency_header(self):
        contracts_root = self.contracts
        source = contracts_root / "v2" / "openapi.yaml"
        source.parent.mkdir(parents=True)
        document = {"openapi": "3.1.0", "paths": {"/v2/intents": {"post": {"parameters": []}}}}
        errors = validate_mutating_idempotency(document, source, contracts_root)
        self.assertTrue(any("must require Idempotency-Key header" in item for item in errors))

    def test_v2_mutation_accepts_required_component_header(self):
        contracts_root = self.contracts
        source = contracts_root / "v2" / "openapi.yaml"
        source.parent.mkdir(parents=True)
        document = {
            "openapi": "3.1.0",
            "components": {"parameters": {"IdempotencyKey": {"name": "Idempotency-Key", "in": "header", "required": True}}},
            "paths": {"/v2/intents": {"post": {"parameters": [{"$ref": "#/components/parameters/IdempotencyKey"}]}}},
        }
        self.assertEqual([], validate_mutating_idempotency(document, source, contracts_root))

    def test_v1_compatibility_baseline_is_not_retroactively_restricted(self):
        source = self.contracts / "v1" / "openapi.yaml"
        source.parent.mkdir(parents=True)
        document = {"openapi": "3.1.0", "paths": {"/v1/intents": {"post": {"parameters": []}}}}
        self.assertEqual([], validate_mutating_idempotency(document, source, self.contracts))

    def test_internal_pointer_is_allowed(self):

    def test_internal_pointer_is_allowed(self):
        self.write_yaml("schema:\n  $ref: '#/components/schemas/Task'\n")
        self.assertEqual(validate_contracts(self.root), [])


if __name__ == "__main__":
    unittest.main()
