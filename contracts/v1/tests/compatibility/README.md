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

## Stage 1 Chat Bridge fixtures

- `chat-message-envelope.example.json` is a positive ciphertext-only message/envelope example; the payload contains no message plaintext or private key material.
- `chat-owner-permission-denied.example.json` records the fail-closed denial of owner-only grant operations from a device session.
- `chat-plaintext-rejected.example.json` is a negative fixture: the extra `body` property must be rejected by the closed message-submission schema.
- `chat-unknown-scope-denied.example.json`, `chat-analysis-without-consent-denied.example.json` and `chat-idempotency-conflict.example.json` cover unknown scopes, missing one-time consent and conflicting idempotency fingerprints.

The Chat Bridge schema is `../jsonschema/chat-bridge.schema.json`; OpenAPI operations reference its Draft 2020-12 definitions directly. These fixtures describe contract shape and policy expectations; they do not claim that runtime routes or cryptographic operations are implemented.

Executable shape checks live in `scripts/tests/test_chat_bridge_contract.py` and run with `python -m unittest scripts.tests.test_chat_bridge_contract`; they validate the schema, positive/negative payloads and the required OpenAPI path surface.


- `chat-conversation-create.example.json` covers owner-only empty conversation creation, omitted/empty title, overlong title and unknown-field rejection, required idempotency, identical retry replay and conflicting-key rejection. The returned conversation has zero messages, `LOCAL_ONLY` sync state and no device grants or sync selection.
