# Contracts v1

Canonical machine-readable contracts for GLAFIRA. Schemas are versioned independently from generated SDKs.

- `openapi.yaml`: versioned HTTP interface surface for authenticated clients of the owner-operated Stage 1 Mother server. The server host is the owner's own computer; exact host OS/hardware are validated separately.
- `jsonschema/`: canonical JSON Schema Draft 2020-12 assets.
- `tests/compatibility/`: contains a small set of positive example fixtures and one expected-denial authorization example (`agent-denied-scopes.example.json`). These are illustrative payloads, not an executable authorization test or compatibility harness. Negative schema cases, replay, concurrency and backward/forward compatibility fixtures, plus an executable harness, are not yet complete.
- `generated/kotlin/`, `generated/swift/`, `generated/csharp/`: generated artifacts only; do not hand-edit or create empty placeholders. Generator, version, templates and invocation must be pinned in an ADR before committing generated code.

## Compatibility and idempotency policy

Contracts v1 remains the compatibility baseline. Its existing request/response shapes and local health-profile semantics are preserved; do not silently tighten v1 validation or change its response constants. Breaking changes are introduced under a new major contract version with migration notes and a documented compatibility window.

Contracts v2 is the Stage 1 server-facing baseline. Every mutating operation in v2 requires an Idempotency-Key header and a stable operation identity. Retries reuse the same key; a key reused with a different request fingerprint is rejected as a conflict. The server persists the idempotency outcome and emits a durable acknowledgement only after commit. The v2 intent envelope additionally requires its idempotency_key field. A 202 response returns a durable operation receipt with a stable operation_id and Location; clients can recover an uncertain response by looking up the same idempotency_key. The initial maximum retry-validity window is 90 days: server idempotency results are retained for at least 90 days, matching the approved full-journal retention. Client outbox entries are not replayed automatically after that window; they become EXPIRED and require owner review/re-submission.

Event schema versions are independent from REST API versions. Every WebSocket/SSE event envelope carries a stable event_id, event_type and schema_version. Additive compatible changes may remain within the supported event major version; incompatible changes require a new event schema version and a documented client migration/compatibility window. Unknown event schema versions fail closed without advancing the client's durable cursor.

The 90-day retry horizon is measured from operation creation. The client must preserve its original operation_id/idempotency_key and request fingerprint for every retry. After expiry, it must not generate a new key automatically for the same uncertain side effect.

Unknown intent names, schema versions, agent scopes, ledger operation types and policy-decision values fail closed. Confidence is never authorization. Model output is untrusted input.

## Data handling

Trace identifiers are opaque scoped references. Hashes do not replace access controls. General audit/telemetry does not include prompts, responses, secrets or raw tool payloads. `tokens_spent` in trace events is model usage, not a commercial ledger posting.


## Stage 1 Chat Bridge

The additive local Chat Bridge surface is defined in `openapi.yaml` under `/bridge/v1/chat/*` and in `jsonschema/chat-bridge.schema.json`. It uses bounded device-bound cursors, ciphertext-only message payloads, independent device/conversation permission scopes, explicit selected-chat synchronization, per-message one-time local analysis consent, durable 90-day idempotency receipts and a 30-day owner-controlled Trash lifecycle. See [ADR-0026](../../docs/architecture/adr/0026-chat-bridge-wire-contract.md). This is a wire contract only; route handlers, persistence, UI and cryptographic primitives are separate tasks.

Device encryption keys are registered separately from Ed25519 device signing identities. The Chat Bridge accepts only Tink protobuf public keysets serialized without secret material, with explicit HPKE X25519/HKDF-SHA256/AES-128-GCM identifiers and monotonic per-device key versions. Registration is device-authenticated and grants no chat permissions; conversation-scoped public-key lookup is owner-authenticated. Private keysets and plaintext content keys never enter the contract. Runtime routes and cryptographic integration remain separate tasks.

Version 2 wrapped-content-key envelopes use a separate additive schema and `/key-envelopes/v2` operations. They bind each opaque wrapped Tink content-key keyset to the exact recipient device HPKE `device_key_id` and `device_key_version`. The existing v1 envelope schema and routes remain unchanged for legacy records; v1 data is never silently rewritten or upgraded.

V2 wrapped-content-key envelopes bind the exact recipient HPKE key ID and monotonic key version. X25519 encapsulated keys are canonical base64 encodings of exactly 32 bytes; ciphertext is also required to be canonical base64. V2 history is read in bounded pages (up to 64 items) with an opaque cursor bound to the authenticated device and conversation. Matching idempotent retries return the original durable receipt after key rotation, but a new write must use the currently active recipient key version. Legacy v1 records remain readable and are never rewritten.
