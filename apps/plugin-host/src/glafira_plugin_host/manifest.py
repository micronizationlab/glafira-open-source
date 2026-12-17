"""Strict signed plugin manifest parsing and schema validation."""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

MAX_MANIFEST_BYTES = 65_536
_PLUGIN_ID = re.compile(r"^[a-z][a-z0-9-]{2,47}$")
_TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_CAPABILITY = re.compile(r"^[a-z][a-z0-9_.:-]{1,63}$")
_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:[-+][a-zA-Z0-9.-]+)?$")
_MANIFEST_KEYS = {
    "manifest_version", "plugin_id", "publisher_id", "version",
    "entrypoint", "entrypoint_sha256", "requested_capabilities", "tools", "signature",
}
_TOOL_KEYS = {"name", "description", "capability", "input_schema"}


class ManifestError(ValueError):
    """Manifest is malformed, untrusted or outside the supported contract."""


@dataclass(frozen=True, slots=True)
class ToolManifest:
    name: str
    description: str
    capability: str
    input_schema: dict[str, Any]


@dataclass(frozen=True, slots=True)
class PluginManifest:
    plugin_id: str
    publisher_id: str
    version: str
    entrypoint: str
    entrypoint_sha256: str
    requested_capabilities: frozenset[str]
    tools: tuple[ToolManifest, ...]
    canonical_payload: bytes


def _canonical_json(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _validate_input_schema(schema: Any) -> dict[str, Any]:
    if not isinstance(schema, dict) or set(schema) - {"type", "properties", "required", "additionalProperties"}:
        raise ManifestError("unsupported tool input schema")
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        raise ManifestError("tool schema must be a closed object")
    properties = schema.get("properties")
    required = schema.get("required")
    if not isinstance(properties, dict) or len(properties) > 24:
        raise ManifestError("tool schema properties are invalid")
    if (not isinstance(required, list) or any(not isinstance(item, str) for item in required)
        or len(required) != len(set(required)) or set(required) != set(properties)):
        raise ManifestError("all tool parameters must be explicitly required")
    for name, spec in properties.items():
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", name):
            raise ManifestError("tool parameter name is invalid")
        if not isinstance(spec, dict) or set(spec) - {"type", "description"}:
            raise ManifestError("tool parameter schema is invalid")
        if spec.get("type") not in {"string", "integer", "boolean"}:
            raise ManifestError("only string, integer and boolean parameters are supported")
        if "description" in spec and (not isinstance(spec["description"], str) or len(spec["description"]) > 256):
            raise ManifestError("tool parameter description is invalid")
    return schema


def parse_and_verify_manifest(raw: bytes, trusted_publishers: dict[str, bytes]) -> PluginManifest:
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_MANIFEST_BYTES:
        raise ManifestError("manifest is empty or exceeds the size limit")
    try:
        document = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ManifestError("manifest is not valid UTF-8 JSON") from error
    if not isinstance(document, dict) or set(document) != _MANIFEST_KEYS:
        raise ManifestError("manifest fields do not match the supported versioned contract")
    if type(document["manifest_version"]) is not int or document["manifest_version"] != 1:
        raise ManifestError("unsupported manifest version")
    plugin_id = document["plugin_id"]
    publisher_id = document["publisher_id"]
    version = document["version"]
    entrypoint = document["entrypoint"]
    entrypoint_sha256 = document["entrypoint_sha256"]
    if not isinstance(plugin_id, str) or not _PLUGIN_ID.fullmatch(plugin_id):
        raise ManifestError("plugin ID is invalid")
    if not isinstance(publisher_id, str) or publisher_id not in trusted_publishers:
        raise ManifestError("plugin publisher is not trusted")
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise ManifestError("plugin version is invalid")
    if (
        not isinstance(entrypoint, str) or not entrypoint.endswith(".py")
        or entrypoint.startswith("/") or "\\" in entrypoint
        or ".." in entrypoint.replace("\\", "/").split("/")
        or ":" in entrypoint
    ):
        raise ManifestError("plugin entrypoint must be a safe relative Python file")
    if not isinstance(entrypoint_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", entrypoint_sha256):
        raise ManifestError("plugin entrypoint digest is invalid")
    requested = document["requested_capabilities"]
    if (
        not isinstance(requested, list) or len(requested) > 32
        or any(not isinstance(item, str) or not _CAPABILITY.fullmatch(item) for item in requested)
        or len(set(requested)) != len(requested)
    ):
        raise ManifestError("requested capabilities are invalid")
    raw_tools = document["tools"]
    if not isinstance(raw_tools, list) or not 1 <= len(raw_tools) <= 32:
        raise ManifestError("plugin must declare between 1 and 32 tools")
    tools: list[ToolManifest] = []
    names: set[str] = set()
    for item in raw_tools:
        if not isinstance(item, dict) or set(item) != _TOOL_KEYS:
            raise ManifestError("tool declaration fields are invalid")
        name, description, capability = item["name"], item["description"], item["capability"]
        if not isinstance(name, str) or not _TOOL_NAME.fullmatch(name) or name in names:
            raise ManifestError("tool name is invalid or duplicated")
        if not isinstance(description, str) or not description.strip() or len(description) > 512:
            raise ManifestError("tool description is invalid")
        if not isinstance(capability, str) or not _CAPABILITY.fullmatch(capability) or capability not in requested:
            raise ManifestError("tool capability must be explicitly requested")
        names.add(name)
        tools.append(ToolManifest(name, description, capability, _validate_input_schema(item["input_schema"])))
    signature_text = document["signature"]
    if not isinstance(signature_text, str) or len(signature_text) > 256:
        raise ManifestError("manifest signature is invalid")
    unsigned = dict(document)
    unsigned.pop("signature")
    try:
        signature = base64.b64decode(signature_text, validate=True)
        Ed25519PublicKey.from_public_bytes(trusted_publishers[publisher_id]).verify(signature, _canonical_json(unsigned))
    except (ValueError, InvalidSignature) as error:
        raise ManifestError("manifest signature verification failed") from error
    return PluginManifest(
        plugin_id=plugin_id,
        publisher_id=publisher_id,
        version=version,
        entrypoint=entrypoint,
        entrypoint_sha256=entrypoint_sha256,
        requested_capabilities=frozenset(requested),
        tools=tuple(tools),
        canonical_payload=_canonical_json(unsigned),
    )
