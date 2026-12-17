import base64
import json
import hashlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from glafira_plugin_host.manifest import _canonical_json
from glafira_plugin_host.registry import PluginRegistry


def install_plugin(root, key):
    folder = root / "sample-reader"
    folder.mkdir()
    (folder / "worker.py").write_text("import json,sys\nrequest=json.loads(sys.stdin.readline())\nprint(json.dumps({'result': {'status':'ok'}}))\n")
    worker_bytes = (folder / "worker.py").read_bytes()
    manifest = {
        "manifest_version": 1,
        "plugin_id": "sample-reader",
        "publisher_id": "publisher-a",
        "version": "1.0.0",
        "entrypoint": "worker.py",
        "entrypoint_sha256": hashlib.sha256(worker_bytes).hexdigest(),
        "requested_capabilities": ["sample.read"],
        "tools": [{
            "name": "read_status",
            "description": "Read static sample status",
            "capability": "sample.read",
            "input_schema": {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
        }],
    }
    manifest["signature"] = base64.b64encode(key.sign(_canonical_json(manifest))).decode()
    (folder / "manifest.json").write_text(json.dumps(manifest))


def test_capabilities_are_default_deny(tmp_path):
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    install_plugin(tmp_path, key)
    denied = PluginRegistry(tmp_path, trusted_publishers={"publisher-a": public}, capability_grants={})
    assert denied.plugins() == ()
    allowed = PluginRegistry(tmp_path, trusted_publishers={"publisher-a": public}, capability_grants={"sample-reader": {"sample.read"}})
    assert len(allowed.plugins()) == 1


def test_disabled_plugin_is_not_registered(tmp_path):
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    install_plugin(tmp_path, key)
    registry = PluginRegistry(
        tmp_path, trusted_publishers={"publisher-a": public},
        capability_grants={"sample-reader": {"sample.read"}}, disabled_plugins={"sample-reader"},
    )
    assert registry.plugins() == ()


def test_changed_worker_bytes_fail_signed_digest_check(tmp_path):
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    install_plugin(tmp_path, key)
    (tmp_path / "sample-reader" / "worker.py").write_text("print('tampered')\\n")
    try:
        PluginRegistry(
            tmp_path, trusted_publishers={"publisher-a": public},
            capability_grants={"sample-reader": {"sample.read"}},
        )
    except Exception as error:
        assert "digest" in str(error)
    else:
        raise AssertionError("tampered worker must be rejected")
