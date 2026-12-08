from __future__ import annotations

import unittest

from glafira_core.operation_schemas import validate_operation_payload


class OperationPayloadSchemaTests(unittest.TestCase):
    def validate(self, operation_type: str, payload: dict, *, domain: str = "notes", version: int = 1) -> None:
        validate_operation_payload(
            domain=domain, operation_type=operation_type,
            schema_version=version, payload=payload,
        )

    def test_supported_note_schemas_accept_only_declared_free_text_fields(self) -> None:
        self.validate("note.create", {"text": "hello", "labels": ["work", "personal"]})
        self.validate("note.update", {"text": "updated"})
        self.validate("note.update", {"labels": []})
        self.validate("note.delete", {})

    def test_unknown_domain_operation_version_and_fields_fail_closed(self) -> None:
        for kwargs in (
            {"domain": "tasks", "operation_type": "note.create", "version": 1, "payload": {"text": "x"}},
            {"domain": "notes", "operation_type": "task.create", "version": 1, "payload": {"text": "x"}},
            {"domain": "notes", "operation_type": "note.create", "version": 2, "payload": {"text": "x"}},
            {"domain": "notes", "operation_type": "note.create", "version": 1.0, "payload": {"text": "x"}},
            {"domain": "notes", "operation_type": "note.create", "version": True, "payload": {"text": "x"}},
            {"domain": "notes", "operation_type": "note.create", "version": 1, "payload": {"text": "x", "owner_id": "bad"}},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.validate(
                    kwargs["operation_type"], kwargs["payload"],
                    domain=kwargs["domain"], version=kwargs["version"],
                )

    def test_required_fields_types_and_empty_update_are_rejected(self) -> None:
        invalid = (
            ("note.create", {}),
            ("note.create", {"text": 7}),
            ("note.create", {"text": "x", "labels": "work"}),
            ("note.create", {"text": "x", "labels": ["x" * 129]}),
            ("note.update", {}),
            ("note.update", {"text": None}),
            ("note.delete", {"text": "not allowed"}),
        )
        for operation_type, payload in invalid:
            with self.subTest(operation_type=operation_type, payload=payload), self.assertRaises(ValueError):
                self.validate(operation_type, payload)

    def test_recognizable_auth_material_is_rejected_under_free_text_keys(self) -> None:
        for text in (
            "Bearer abcdefghijklmnop",
            "authorization: Bearer abcdefghijklmnop",
            "-----BEGIN PRIVATE KEY-----",
            "sk-1234567890abcdefghijk",
            "0123456789abcdef0123456789abcdef",
            "client_secret=abc123",
            "token=abc123",
            "AWS_SECRET_ACCESS_KEY=" + "A" * 40,
            "AIza" + "A" * 35,
            "ghs_" + "A" * 40,
            "ya29." + "A" * 30,
            "copied JWT: abcdefgh.ijklmnop.qrstuvwx in prose",
            "prefix 0123456789abcdef0123456789abcdef suffix",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.validate("note.create", {"text": text})

    def test_supplementary_plane_labels_use_code_point_limits(self) -> None:
        self.validate("note.create", {"text": "hello", "labels": ["😀" * 65]})
        with self.assertRaises(ValueError):
            self.validate("note.create", {"text": "hello", "labels": ["😀" * 129]})

    def test_public_uuid_values_are_allowed_in_free_text_and_labels(self) -> None:
        public_uuid = "123e4567-e89b-12d3-a456-426614174000"
        self.validate("note.create", {"text": f"Reference {public_uuid}", "labels": [public_uuid]})

    def test_ordinary_free_text_is_not_treated_as_a_secret(self) -> None:
        self.validate("note.create", {"text": "Обычная заметка: план на завтра."})


if __name__ == "__main__":
    unittest.main()
