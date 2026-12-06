# Contracts v1

Canonical machine-readable contracts for GLAFIRA. Schemas are versioned independently from generated SDKs.

- `openapi.yaml`: versioned HTTP interface surface for authenticated clients of the owner-operated Stage 1 Mother server. The server host is the owner's own computer; exact host OS/hardware are validated separately.
- `jsonschema/`: canonical JSON Schema Draft 2020-12 assets.
- `tests/compatibility/`: contains a small set of positive example fixtures and one expected-denial authorization example (`agent-denied-scopes.example.json`). These are illustrative payloads, not an executable authorization test or compatibility harness. Negative schema cases, replay, concurrency and backward/forward compatibility fixtures, plus an executable harness, are not yet complete.
- `generated/kotlin/`, `generated/swift/`, `generated/csharp/`: generated artifacts only; do not hand-edit or create empty placeholders. Generator, version, templates and invocation must be pinned in an ADR before committing generated code.

## Compatibility and idempotency policy

REST API versions are explicit in the path (/v1) and OpenAPI info version. Additive optional fields may be introduced within v1 only if old consumers safely ignore them and fixtures prove compatibility. Tightening validation, changing meaning/units/enums, removing fields or changing authority semantics is potentially breaking. Breaking changes require v2, migration notes and a documented compatibility window.

Every mutating operation requires an Idempotency-Key header. A retry of the same logical operation must reuse the same key and operation identity; a key reused with a different request fingerprint is rejected as a conflict. The server persists the idempotency outcome for at least the maximum accepted retry horizon and returns a durable operation status/acknowledgement only after commit.

Event schema versions are independent from REST API versions. Every WebSocket/SSE event envelope carries a stable event_id, event_type and schema_version; additive compatible changes may remain within the supported event major version, while incompatible changes require a new event schema version and a documented client migration/compatibility window. Unknown event schema versions fail closed without advancing the client's durable cursor.

Unknown intent names, schema versions, agent scopes, ledger operation types and policy-decision values fail closed. Confidence is never authorization. Model output is untrusted input.

## Data handling

Trace identifiers are opaque scoped references. Hashes do not replace access controls. General audit/telemetry does not include prompts, responses, secrets or raw tool payloads. `tokens_spent` in trace events is model usage, not a commercial ledger posting.
