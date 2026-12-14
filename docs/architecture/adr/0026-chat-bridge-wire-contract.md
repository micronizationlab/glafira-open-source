# ADR-0026 — Stage 1 Chat Bridge wire contract

- **Status:** Accepted — contract-only decision within the standing Stage 1 delegation
- **Date:** 2026-12-14
- **Related:** Issue #590; owner decisions in #522; ADR-0020; Contracts v1

## Context

Android Chat #501 and the separate Mother Desktop chat work need one versioned local Core Lite wire contract. The repository already has an OpenAPI 3.1 / JSON Schema Draft 2020-12 contract, device-scoped Bridge cursor patterns, durable tombstones and a 90-day idempotency horizon. A second API description or custom crypto format would create avoidable compatibility and security risk.

ADR-0020 is normative for authority, selected-chat sync, per-message analysis consent, device-scoped scopes, key separation and the 30-day Trash lifecycle. This ADR translates those accepted decisions into additive wire shapes; it does not authorize runtime routes, persistence, UI or cryptographic implementation.

## Decision

1. Extend only `contracts/v1/openapi.yaml` and the existing Draft 2020-12 JSON Schema directory. The new schema is `chat-bridge.schema.json`; no parallel API/schema toolchain is introduced.
2. Chat metadata and message reads are bounded to 100 records per page. Cursors are opaque and bound to the authenticated device and conversation. A cursor error, unknown schema version or expired retention window fails closed and never advances a durable client cursor.
3. Message bodies are ciphertext-only. The contract uses library-neutral algorithm identifiers: AES-256-GCM for content encryption and HPKE base mode with X25519/HKDF-SHA256 and AES-128-GCM for per-device content-key wrapping. This names the interoperable cryptographic suite, not a custom implementation or a mandate to expose Tink internals. The implementation task must use an audited compatible library; custom cryptography remains prohibited. Ed25519 is signing-only.
4. Permission grants are default-deny and bind exactly one enrolled device, one conversation and one or more independent scopes: `chat.read`, `chat.send`, `chat.sync`, `chat.analyze`, `chat.delete`. Grant and revoke are owner-only; pairing does not imply chat permission.
5. Selected-chat synchronization is an explicit device-scoped operation. Deselect/revoke cancels unsent queued work; in-flight or unknown outcomes are quarantined and reconciled by stable operation identity, never silently replayed.
6. Local Mother analysis requires explicit one-time consent for each message and `chat.analyze`. Revocation cancels not-yet-started analysis or quarantines uncertain outcomes. Completed processing and an answer already shown cannot be recalled; the content is not reused for future memory extraction, training or external-provider egress.
7. Every mutation requires `Idempotency-Key`, a stable operation identity and a request fingerprint. A durable receipt is emitted only after commit. Outcomes are retained for at least 90 days; expired uncertain operations cannot be automatically resubmitted with a new key.
8. Message requests are bounded to 1 MiB. Trash lasts 30 days and exposes `purge_at`; restore does not re-enable synchronization. Early permanent deletion is owner-only. Local deletion does not delete a remote copy, and verified backups retain their independent lifecycle. Attachments remain separate explicit transfer operations.

## Alternatives considered

- **Create a parallel unversioned chat API:** rejected because Android and Desktop would have competing contracts and separate compatibility tooling.
- **Reuse generic project/task change payloads for chat bodies:** rejected because encrypted message envelopes, per-message consent and chat-specific retention need explicit typed semantics.
- **Transmit plaintext to simplify UI integration:** rejected by ADR-0020's E2EE and privacy boundary.
- **Bind the contract to one crypto library's internal API:** rejected; wire identifiers remain standards-based so the audited implementation can be evaluated independently.
- **Automatically synchronize every conversation or infer consent from pairing:** rejected by selected-chat privacy and least-privilege grants.

## Compatibility and implementation boundary

The change is additive to Contracts v1. Existing v1 endpoints, schemas and response constants remain unchanged. Unknown scope names, operation states, algorithm identifiers and schema versions fail closed. Positive and negative fixtures cover ciphertext-only messages, device-session denial of owner operations and plaintext-field rejection.

This ADR does not implement route handlers, database migrations, Android/Desktop UI, key storage, cryptographic primitives, analysis execution or attachment transfer. Those remain separate implementation tasks consuming this contract after compatibility validation.


## Owner confirmation — conversation creation (#651)

On 2026-12-14 the repository owner explicitly confirmed the conservative creation rule proposed in Issue #651:

- Only a current authenticated owner session may create a conversation; device-only sessions are denied.
- Creation accepts only an optional bounded title and creates an empty conversation with `message_count=0`, `lifecycle=ACTIVE` and `sync_state=LOCAL_ONLY`.
- Creation grants no device scopes or permissions.
- Creation does not select the conversation for synchronization or enable synchronization.
- Device permissions and sync selection remain separate, explicit owner-authorized operations.

The additive `POST /bridge/v1/chat/conversations` operation encodes this decision. It requires an `Idempotency-Key`; identical retries return the original durable creation result, while a conflicting fingerprint returns 409. This does not authorize runtime implementation or alter any existing route.
