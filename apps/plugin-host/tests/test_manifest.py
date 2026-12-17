import base64
import json
import hashlib

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from glafira_plugin_host.manifest import ManifestError, _canonical_json, parse_and_verify_manifest


def signed_manifest(private_key, **overrides):
    document = {
        "manifest_version": 1,
        "plugin_id": "sample-reader",
        "publisher_id": "publisher-a",
        "version": "1.0.0",
        "entrypoint": "worker.py",
        "entrypoint_sha256": hashlib.sha256(b"worker fixture").hexdigest(),
        "requested_capabilities": ["sample.read"],
        "tools": [{
            "name": "read_status",
            "description": "Read static sample status",
            "capability": "sample.read",
            "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        }],
    }
    document.update(overrides)
    document["signature"] = base64.b64encode(private_key.sign(_canonical_json(document))).decode("ascii")
    return json.dumps(document).encode()


def test_signed_manifest_verifies_and_parses():
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    parsed = parse_and_verify_manifest(signed_manifest(key), {"publisher-a": public})
    assert parsed.plugin_id == "sample-reader"
    assert parsed.tools[0].name == "read_status"


def test_unknown_publisher_and_tampered_manifest_fail_closed():
    key = Ed25519PrivateKey.generate()
    raw = signed_manifest(key)
    with pytest.raises(ManifestError):
        parse_and_verify_manifest(raw, {})
    tampered = json.loads(raw)
    tampered["version"] = "2.0.0"
    with pytest.raises(ManifestError):
        parse_and_verify_manifest(json.dumps(tampered).encode(), {
            "publisher-a": key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        })


def test_unknown_fields_and_path_traversal_are_rejected():
    key = Ed25519PrivateKey.generate()
    with pytest.raises(ManifestError):
        parse_and_verify_manifest(signed_manifest(key, extra="no"), {
            "publisher-a": key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        })
    with pytest.raises(ManifestError):
        parse_and_verify_manifest(signed_manifest(key, entrypoint="../escape.py"), {
            "publisher-a": key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        })


def test_manifest_size_is_bounded():
    with pytest.raises(ManifestError):
        parse_and_verify_manifest(b" " * 65_537, {})
