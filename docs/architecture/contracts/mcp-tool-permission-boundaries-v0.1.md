# MCP / Tool Permission Boundaries v0.1

**Status:** Documentation contract; no implementation mechanism selected.

## Authority boundaries

- Mother Core is the sole authority for owner identity, device identity, sessions, permissions and operation outcomes.
- An MCP server, tool provider, model provider or agent is not an authority.
- Tool availability does not imply permission.
- Model output, tool metadata and provider claims cannot grant, expand or renew permissions.
- Bridge is authenticated transport only and cannot bypass Mother Core policy.

## Operation mapping

Every tool invocation that can cause an effect must map to the Operation contract and its lifecycle. Read-only tool calls must still be scoped to the requesting Owner, Device, Session and granted permission.

For any operation with a possible external or durable effect:

- an idempotency key is required;
- the request is validated and authorized by Mother Core;
- authorization is rechecked at commit time;
- security-critical effects require the applicable durable audit evidence;
- duplicate operation identifiers with the same fingerprint return the same outcome;
- a conflicting fingerprint is denied;
- audit unavailability denies protected transitions.

A tool provider response is evidence about transport/provider execution only; it does not replace the authoritative operation receipt.

## Permission and data boundaries

- Tool calls cannot bypass permission checks or step-up requirements.
- No implicit permission inheritance from device registration, active session, agent assignment or model selection.
- Owner memory content is not exposed to a tool or model without explicit permission and the applicable redaction boundary.
- Tool arguments and results must be minimized to the authorized scope.
- Secrets, credentials, raw challenge material, prompts, model outputs and owner memory content must not be written to logs or audit metadata.

## Failure semantics

- Permission denied: do not invoke the effectful tool.
- Session expired or revoked: deny and require the owner-controlled re-authentication path.
- Policy version mismatch: deny or require authoritative re-evaluation; never accept stale cached permission.
- Commit-time authorization failure: do not commit the effect.
- Audit unavailable for a security-critical operation: deny the protected transition.
- Provider timeout or ambiguous response: report an unknown/pending outcome until reconciled with Mother Core; do not claim success.

## Non-goals

No MCP runtime, provider adapter, agent framework, permission storage, token, challenge, database, cryptographic, retry or locking mechanism is selected. No runtime/build dependency is added.
