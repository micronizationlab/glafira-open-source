"""Executable shape checks for the versioned Stage 1 Chat Bridge contract."""
from __future__ import annotations

import base64
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "contracts/v1/jsonschema/chat-bridge.schema.json"
FIXTURES = ROOT / "contracts/v1/tests/compatibility"
OPENAPI_PATH = ROOT / "contracts/v1/openapi.yaml"


def load_schema():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def validator_for(schema, definition):
    root = {
        "$schema": schema["$schema"],
        "$defs": schema["$defs"],
        "$ref": f"#/$defs/{definition}",
    }
    return Draft202012Validator(root)


class ChatBridgeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load_schema()

    def fixture(self, name):
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

    def test_encrypted_message_fixture_is_valid(self):
        fixture = self.fixture("chat-message-envelope.example.json")
        self.assertTrue(fixture["expected_schema_valid"])
        validator_for(self.schema, "MessageSubmission").validate(
            fixture["message_submission"]
        )

    def test_plaintext_message_field_is_rejected(self):
        fixture = self.fixture("chat-plaintext-rejected.example.json")
        self.assertFalse(fixture["expected_schema_valid"])
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "MessageSubmission").validate(
                fixture["invalid_payload"]
            )

    def test_unknown_permission_scope_is_rejected(self):
        fixture = self.fixture("chat-unknown-scope-denied.example.json")
        self.assertEqual("deny", fixture["expected_policy_decision"])
        validator = validator_for(self.schema, "Scope")
        for scope in fixture["requested_scopes"]:
            if scope == "chat.admin":
                with self.assertRaises(ValidationError):
                    validator.validate(scope)
            else:
                validator.validate(scope)

    def test_device_session_cannot_grant_owner_permissions(self):
        fixture = self.fixture("chat-owner-permission-denied.example.json")
        self.assertEqual("device", fixture["session_type"])
        self.assertEqual("current_owner_session", fixture["required_authority"])
        self.assertEqual(403, fixture["expected_http_status"])

    def test_analysis_requires_explicit_one_time_consent(self):
        fixture = self.fixture("chat-analysis-without-consent-denied.example.json")
        self.assertFalse(fixture["one_time_owner_consent"])
        self.assertEqual("deny", fixture["expected_policy_decision"])
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "AnalysisConsent").validate({"consent": False})

    def test_idempotency_conflict_does_not_create_a_second_effect(self):
        fixture = self.fixture("chat-idempotency-conflict.example.json")
        self.assertEqual(
            fixture["first_request"]["idempotency_key"],
            fixture["retry_request"]["idempotency_key"],
        )
        self.assertNotEqual(
            fixture["first_request"]["request_fingerprint"],
            fixture["retry_request"]["request_fingerprint"],
        )
        self.assertEqual(409, fixture["expected_http_status"])
        self.assertEqual(1, fixture["expected_effects_created"])

    def test_device_hpke_public_key_registration_fixture_is_valid(self):
        fixture = self.fixture("chat-device-hpke-key-registration.example.json")
        self.assertTrue(fixture["expected_schema_valid"])
        validator_for(self.schema, "DeviceEncryptionKeyRegistration").validate(
            fixture["registration"]
        )
        record = {
            "device_id": "device-01",
            **{
                key: value
                for key, value in fixture["registration"].items()
                if key != "schema_version"
            },
            "created_at": "2026-12-14T00:00:00Z",
            "status": "ACTIVE",
        }
        validator_for(self.schema, "DeviceEncryptionKeyRecord").validate(record)

    def test_device_hpke_key_registration_rejects_private_material_and_non_hpke_algorithms(self):
        fixture = self.fixture("chat-device-hpke-key-registration.example.json")
        invalid_private = dict(fixture["registration"], private_keyset="must-never-be-sent")
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "DeviceEncryptionKeyRegistration").validate(
                invalid_private
            )
        invalid_algorithm = dict(fixture["registration"], kem="ED25519")
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "DeviceEncryptionKeyRegistration").validate(
                invalid_algorithm
            )

    def test_v2_key_envelope_fixture_binds_exact_recipient_key_version(self):
        fixture = self.fixture("chat-key-envelope-v2.example.json")
        self.assertTrue(fixture["expected_schema_valid"])
        envelope = fixture["envelope"]
        validator_for(self.schema, "WrappedContentKeyV2").validate(envelope)
        encapsulated_key = base64.b64decode(envelope["encapsulated_key"], validate=True)
        self.assertEqual(len(encapsulated_key), 32)
        collection = {
            "schema_version": "2.0",
            "conversation_id": "conversation-01",
            "items": [envelope],
            "next_cursor": "opaque-device-conversation-cursor",
            "complete": False,
        }
        validator_for(self.schema, "KeyEnvelopeCollectionV2").validate(collection)
        complete_collection = dict(collection, next_cursor=None, complete=True)
        validator_for(self.schema, "KeyEnvelopeCollectionV2").validate(complete_collection)

    def test_v2_key_envelope_rejects_missing_or_mismatched_recipient_key_version(self):
        fixture = self.fixture("chat-key-envelope-v2.example.json")
        envelope = dict(fixture["envelope"])
        del envelope["device_key_version"]
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "WrappedContentKeyV2").validate(envelope)
        envelope = dict(fixture["envelope"], content_key_format="PLAINTEXT")
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "WrappedContentKeyV2").validate(envelope)

    def test_v2_key_envelope_rejects_noncanonical_base64_and_wrong_x25519_length(self):
        fixture = self.fixture("chat-key-envelope-v2.example.json")
        envelope = dict(fixture["envelope"])
        validator = validator_for(self.schema, "WrappedContentKeyV2")
        envelope["encapsulated_key"] = "MDEyMzQ1Njc4OWFiY2RlZg=="
        with self.assertRaises(ValidationError):
            validator.validate(envelope)
        envelope["encapsulated_key"] = "!" * 44
        with self.assertRaises(ValidationError):
            validator.validate(envelope)
        envelope = dict(fixture["envelope"], ciphertext="not-base64!")
        with self.assertRaises(ValidationError):
            validator.validate(envelope)

    def test_v2_key_envelope_collection_is_bounded_and_cursor_aware(self):
        fixture = self.fixture("chat-key-envelope-v2.example.json")
        envelope = fixture["envelope"]
        collection = {
            "schema_version": "2.0",
            "conversation_id": "conversation-01",
            "items": [envelope] * 65,
            "next_cursor": None,
            "complete": True,
        }
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "KeyEnvelopeCollectionV2").validate(collection)
        collection["items"] = [envelope]
        del collection["next_cursor"]
        with self.assertRaises(ValidationError):
            validator_for(self.schema, "KeyEnvelopeCollectionV2").validate(collection)

    def test_legacy_v1_key_envelope_shape_remains_valid(self):
        legacy = {
            "device_id": "device-02",
            "key_id": "conversation-key-01",
            "algorithm": "HPKE",
            "mode": "BASE",
            "kem": "DHKEM_X25519_HKDF_SHA256",
            "kdf": "HKDF_SHA256",
            "aead": "AES_128_GCM",
            "encapsulated_key": "MDEyMzQ1Njc4OWFiY2RlZg==",
            "ciphertext": "Y2lwaGVydGV4dC1lbmNyeXB0ZWQ="
        }
        validator_for(self.schema, "WrappedContentKey").validate(legacy)

    def test_openapi_exposes_required_chat_bridge_operations_once(self):
        text = OPENAPI_PATH.read_text(encoding="utf-8")
        expected_paths = (
            "/bridge/v1/chat/conversations:",
            "/bridge/v1/chat/conversations/{conversationId}/messages:",
            "/bridge/v1/chat/device-encryption-key:",
            "/bridge/v1/chat/conversations/{conversationId}/device-encryption-keys:",
            "/bridge/v1/chat/conversations/{conversationId}/key-envelopes/v2:",
            "/bridge/v1/chat/conversations/{conversationId}/key-envelopes/v2/{deviceId}:",
            "/bridge/v1/chat/changes:",
            "/bridge/v1/chat/permissions:",
            "/bridge/v1/chat/operations/by-idempotency/{idempotencyKey}:",
            "/bridge/v1/chat/conversations/{conversationId}/trash:",
            "/bridge/v1/chat/conversations/{conversationId}/restore:",
            "/bridge/v1/chat/conversations/{conversationId}/purge:",
        )
        for path in expected_paths:
            self.assertEqual(1, text.count(path), path)
        self.assertIn("name: Idempotency-Key", text)
        self.assertIn("same Idempotency-Key and identical", text)
        self.assertIn("already committed request", text)
        self.assertIn("device/conversation-mismatched cursor", text)
        self.assertIn("key-envelope resync required", text)
        self.assertIn("maximum: 64", text)
        self.assertIn("90 days", text)
        self.assertIn("30-day", text)


if __name__ == "__main__":
    unittest.main()
