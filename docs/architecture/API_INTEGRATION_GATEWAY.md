# API Integration Gateway

**Status:** architecture specification; no unified gateway or connector runtime is claimed as implemented.
**Owner:** WS05 Integration Hub, with WS06 authorization/identity, WS01 orchestration and WS04 durable task lifecycle.

## 1. Purpose

Provide one typed, auditable integration boundary for external APIs and services. A model or workflow may request a capability; it may not perform arbitrary network access or handle raw credentials directly.

The gateway normalizes connector lifecycle, schemas, credential references, retries, quotas, provenance and actual execution status while preserving service-specific semantics.

## 2. Connector adapter contract

Each connector declares:

- stable connector ID/version, service and supported API version;
- typed operations and request/response schemas;
- authentication method and required credential references;
- required scopes, resource/tenant boundaries and owner-policy capability IDs;
- connection lifecycle and health semantics;
- rate/quota limits, retryable error codes and Retry-After behavior;
- idempotency support and side-effect classification per operation;
- timeout, cancellation and pagination/cursor semantics;
- data classification, retention and redaction rules;
- provenance and verification evidence returned after execution.

A connector is not active merely because it appears in documentation. It requires a packaged adapter, tested service compatibility and an explicit connection state.

## 3. Connection lifecycle

Expose typed states:

- disconnected — no usable connection;
- connecting — authentication/handshake in progress;
- ready — authenticated and able to perform the declared operations;
- degraded — connected but one or more operations are unavailable or rate-limited;
- expired — credentials/session expired and refresh is required;
- revoked — owner or provider revoked access; do not retry until re-authorized;
- rate-limited — service quota requires a wait;
- unavailable — network, service or platform prerequisite is absent.

A successful TCP connection or HTTP 200 from a health endpoint does not prove every connector operation is authorized or healthy.

## 4. Request and authorization flow

1. Caller submits a typed operation, exact target, arguments, deadline and idempotency key.
2. Gateway validates schema, connector version, resource scope and required preconditions.
3. Identity and owner-policy layers authorize the subject, capability, service, target and autonomy/confirmation level.
4. Secret Manager resolves only the required credential reference into a short-lived adapter context.
5. Connector executes the declared operation and returns a typed result.
6. Gateway verifies the response schema, operation-specific postcondition and provenance.
7. Result/evidence is returned to the caller and a privacy-minimized audit event is emitted.

LLM output is an untrusted proposal. The gateway does not accept a model-generated URL, credential or operation unless the typed adapter and policy explicitly allow it.

## 5. Credentials and privacy

- Store only opaque credential references in connector configuration, task envelopes and workflow state.
- Retrieve secret values just-in-time through SECRET_MANAGER_AND_CREDENTIALS.md.
- Never put raw credentials in model context, browser DOM, frontend state, URLs, logs, traces or general audit events.
- Redact request/response bodies by schema before logging; record operation ID, status, timing, scope reference and evidence pointer instead.
- Apply data minimization, retention and deletion rules owned by the connected domain/service.

## 6. Retry, idempotency and quotas

- Respect provider quotas and Retry-After; use bounded exponential backoff with jitter for retryable failures.
- Do not automatically retry a non-idempotent side effect unless the provider supports an idempotency key or the operation-specific contract proves a safe reconciliation path.
- A timeout after a possible side effect is unknown-outcome; query provider state by operation/idempotency reference before retrying.
- A permanent authorization or validation rejection is not a transient network failure.
- Enforce per-service, per-account, per-user and per-capability concurrency/budget limits from owner policy.
- Pagination uses opaque provider cursors; never infer completeness from a partial page.

## 7. Offline behavior

Local deterministic workflows and permitted device-local capabilities may continue on Android or Server Desktop without a server connection. A remote API operation is unavailable while its required network/session is absent. It may be queued only when the owning domain contract explicitly declares it queueable and defines expiry, idempotency, authorization re-check and duplicate-side-effect handling. Otherwise return a visible pending/unavailable result; do not silently replay a stale action after reconnect.

Shared task state remains owned by server-hosted Mother/WS04. Clients do not become API gateway authorities or invent success while disconnected.

## 8. Evidence and error model

Return a typed result with connector/operation version, correlation and idempotency references, status, provider request ID where safe, timing, retry-after, verified postcondition and evidence pointer. Distinguish validation rejection, policy denial, expired/revoked credentials, rate limiting, retryable failure, permanent failure, unavailable and unknown outcome.

Do not persist raw response bodies by default. Service-specific data retention is declared by the owning domain contract and the configured owner policy.

## 9. Implementation boundaries

This document does not select a gateway framework, API client library, secret-vault product, hosting provider or connector catalog. Those choices require platform/license review, compatibility evidence and separate implementation tasks. The gateway must remain replaceable and must not become a second policy engine or task queue.

## 10. Related specifications

- [Owner Policy and Micro-Intelligence](OWNER_POLICY_AND_MICROINTELLIGENCE.md)
- [Deterministic Micro-Intelligence Runtime](MICROINTELLIGENCE_RUNTIME.md)
- [Secret Manager and Credentials](SECRET_MANAGER_AND_CREDENTIALS.md)
- [Device and Browser Automation](DEVICE_AND_BROWSER_AUTOMATION.md)
- [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md)
- [Task Queue Contract](TASK_QUEUE_CONTRACT.md)

**Implementation status:** specified only. No production connector gateway, credential broker, unified retry service or API automation executor is claimed as implemented.
