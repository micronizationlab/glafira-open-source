# Contracts v1

Canonical machine-readable contracts for GLAFIRA. Schemas are versioned independently from generated SDKs.

- `openapi.yaml`: provisional HTTP interface surface; deployment/transport selection still requires an ADR.
- `jsonschema/`: canonical JSON Schema Draft 2020-12 assets.
- `tests/compatibility/`: contains a small set of positive example fixtures and one expected-denial authorization example (`agent-denied-scopes.example.json`). These are illustrative payloads, not an executable authorization test or compatibility harness. Negative schema cases, replay, concurrency and backward/forward compatibility fixtures, plus an executable harness, are not yet complete.
- `generated/kotlin/`, `generated/swift/`, `generated/csharp/`: generated artifacts only; do not hand-edit or create empty placeholders. Generator, version, templates and invocation must be pinned in an ADR before committing generated code.

## Compatibility policy

Additive optional fields may be introduced within v1 only if old consumers safely ignore them and fixtures prove compatibility. Tightening validation, changing meaning/units/enums, removing fields or changing authority semantics is potentially breaking. Breaking changes require v2, migration notes and an explicit compatibility window.

Unknown intent names, schema versions, agent scopes, ledger operation types and policy-decision values fail closed. Confidence is never authorization. Model output is untrusted input.

## Data handling

Trace identifiers are opaque scoped references. Hashes do not replace access controls. General audit/telemetry does not include prompts, responses, secrets or raw tool payloads. `tokens_spent` in trace events is model usage, not a commercial ledger posting.
