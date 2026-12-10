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
    ("projects", "project.create"): ({"name"}, {"description"}),
    ("projects", "project.update"): (set(), {"name", "description"}),
    ("projects", "project.delete"): (set(), set()),
    ("tasks", "task.create"): ({"title"}, {"description", "project_id", "status", "due_at", "labels"}),
    ("tasks", "task.update"): (set(), {"title", "description", "project_id", "status", "due_at", "labels"}),
    ("tasks", "task.delete"): (set(), set()),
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


def _contains_secret_key(key: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]", "", key.lower())
    return any(part in normalized for part in _SECRET_KEY_PARTS)


def _looks_like_credential(value: str) -> bool:
    candidate = value.strip()
    opaque = any(len(set(match.group())) >= 10 for match in _OPAQUE.finditer(candidate))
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
    if operation_type in {"note.update", "project.update", "task.update"} and not fields:
        raise ValueError(f"{operation_type} requires at least one mutable field")

    for key, value in payload.items():
        if _contains_secret_key(key):
            raise ValueError("secret-bearing fields are not allowed in operation payloads")
        if key in {"text", "name", "title", "description", "project_id", "status", "due_at"}:
            if not isinstance(value, str):
                raise ValueError(f"{key} must be a string")
            limits = {"text": 65536, "name": 160, "title": 240, "description": 4096,
                      "project_id": 128, "status": 32, "due_at": 40}
            if not value.strip() and key not in {"description"}:
                raise ValueError(f"{key} must not be empty")
            if len(value) > limits[key]:
                raise ValueError(f"{key} exceeds its maximum length")
            if key in {"text", "name", "title", "description"} and _looks_like_credential(value):
                raise ValueError(f"{key} contains recognizable credential material")
            if key == "project_id" and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value):
                raise ValueError("project_id must be a safe identifier")
            if key == "status" and value not in {"todo", "in_progress", "done", "cancelled"}:
                raise ValueError("task status is unsupported")
            if key == "due_at":
                from datetime import datetime
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError as error:
                    raise ValueError("due_at must be an ISO-8601 timestamp") from error
                if parsed.tzinfo is None:
                    raise ValueError("due_at must include a timezone")
        elif key == "labels":
            if not isinstance(value, list) or len(value) > 64:
                raise ValueError("labels must be an array of at most 64 strings")
            for label in value:
                if not isinstance(label, str) or not label.strip() or len(label) > 128:
                    raise ValueError("each label must be a non-empty string of at most 128 characters")
                if _looks_like_credential(label):
                    raise ValueError("label contains recognizable credential material")
