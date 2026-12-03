# Contracts v1 compatibility fixtures

Fixtures are grouped by contract and purpose. The canonical JSON Schemas are in ../jsonschema.

Required test classes:
- valid: accepted v1 examples;
- invalid: malformed types, unknown enum values, missing units, out-of-range confidence and unexpected fields;
- authorization: model confidence cannot authorize side effects; agent denied scopes fail closed;
- replay/idempotency: duplicate request/ledger idempotency keys do not create duplicate effects;
- compatibility: prior supported v1 payloads remain accepted after additive optional fields;
- privacy: raw prompt/response/secret fields are rejected from trace events;
- concurrency: concurrent ledger postings preserve accounting invariants and cannot overspend.

Run schema validation with a Draft 2020-12 validator and enable format assertions for date-time. The concrete CI command/tool must be pinned in the contracts-validation ADR; this directory does not silently select a runtime dependency.
