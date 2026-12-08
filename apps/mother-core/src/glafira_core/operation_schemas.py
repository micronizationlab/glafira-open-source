"""Versioned, allowlisted payload schemas for Stage 1 sync operations."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

_SCHEMA_VERSION = 1
_SUPPORTED_FIELDS = {
    ("notes", "note.create"): ({"text"}, {"labels"}),
    ("notes", "note.update"): (set(), {"text", "labels"}),
    ("notes", "note.delete"): (set(), set()),
}
_SECRET_KEY_PARTS = (
    "password", "passwd", "secret", "token", "apikey", "privatekey",
    "credential", "authorization", "bearer", "recovery", "mnemonic",
    "seedphrase", "signingkey", "encryptionkey",
)
_JWT = re.compile(r"\b[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_KNOWN_TOKEN = re.compile(r"(?:sk-|ghp_|gho_|ghs_|github_pat_|xox[baprs]-|AKIA)[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{30,}|ya29\.[0-9A-Za-z_-]{10,}", re.IGNORECASE)
_AUTH_ASSIGNMENT = re.compile(
    r"\b[\w.-]*(?:password|passwd|secret|api[_-]?key|access[_-]?token|refresh[_-]?token|authorization|token)[\w.-]*\s*[:=]",
    re.IGNORECASE,
)
_AWS_SECRET_ASSIGNMENT = re.compile(
    r"\bAWS[_-]?SECRET[_-]?ACCESS[_-]?KEY\s*[:=]\s*[A-Za-z0-9/+=]{32,}",
    re.IGNORECASE,
)
_BEARER = re.compile(r"\bBearer\s+[A-Za-z0-9._~-]{8,}", re.IGNORECASE)
_OPAQUE = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{32,}(?![A-Za-z0-9_-])")
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$")


def _contains_secret_key(key: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", key.lower())
    return any(part in normalized for part in _SECRET_KEY_PARTS)


def _looks_like_credential(value: str) -> bool:
    candidate = value.strip()
    opaque = any(
        not _UUID.fullmatch(match.group()) and len(set(match.group())) >= 10
        for match in _OPAQUE.finditer(candidate)
    )
    return (
        candidate.upper().startswith("-----BEGIN")
        or "PRIVATE KEY-----" in candidate.upper()
        or bool(_BEARER.search(candidate))
        or bool(_AUTH_ASSIGNMENT.search(candidate))
        or bool(_AWS_SECRET_ASSIGNMENT.search(candidate))
        or bool(_JWT.search(candidate))
        or bool(_KNOWN_TOKEN.search(candidate))
        or opaque
    )


def validate_operation_payload(
    *, domain: str, operation_type: str, schema_version: int, payload: Mapping[str, Any]
) -> None:
    """Validate a payload against its exact Stage 1 operation schema.

    Free-text fields are explicitly limited to note text and labels. Heuristics
    reject recognizable credential material but cannot classify every secret
    embedded in arbitrary prose.
    """
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version != _SCHEMA_VERSION
    ):
        raise ValueError(f"unsupported operation payload schema version: {schema_version}")
    if not isinstance(domain, str) or not isinstance(operation_type, str):
        raise ValueError("operation domain and type must be strings")
    if not isinstance(payload, Mapping):
        raise ValueError("operation payload must be an object")

    schema = _SUPPORTED_FIELDS.get((domain, operation_type))
    if schema is None:
        raise ValueError(f"unsupported operation type: {domain}.{operation_type}")
    required, optional = schema
    raw_fields = list(payload.keys())
    if not all(isinstance(key, str) for key in raw_fields):
        raise ValueError("operation payload keys must be strings")
    if any(_contains_secret_key(key) for key in raw_fields):
        raise ValueError("secret-bearing fields are not allowed in operation payloads")
    fields = set(raw_fields)
    unknown = fields - required - optional
    if unknown:
        raise ValueError(f"operation payload contains unsupported fields: {', '.join(sorted(unknown))}")
    missing = required - fields
    if missing:
        raise ValueError(f"operation payload is missing required fields: {', '.join(sorted(missing))}")
    if operation_type == "note.update" and not fields:
        raise ValueError("note.update requires at least one mutable field")

    for key, value in payload.items():
        if _contains_secret_key(key):
            raise ValueError("secret-bearing fields are not allowed in operation payloads")
        if key == "text":
            if not isinstance(value, str):
                raise ValueError("note text must be a string")
            if _looks_like_credential(value):
                raise ValueError("note text contains recognizable credential material")
        elif key == "labels":
            if not isinstance(value, list) or len(value) > 64:
                raise ValueError("note labels must be an array of at most 64 strings")
            for label in value:
                if not isinstance(label, str) or len(label) > 128:
                    raise ValueError("each note label must be a string of at most 128 characters")
                if _looks_like_credential(label):
                    raise ValueError("note label contains recognizable credential material")
