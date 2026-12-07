# ADR-0019 — Stage 1 Model Router Security Policy

- **Status:** Proposed — requires explicit owner acceptance
- **Date:** 2026-12-07
- **Decision owner:** Repository owner
- **Supersedes:** none; security-policy supplement to ADR-0014
- **Related:** ADR-0014, ADR-0017, ADR-0013; Core ModelRouter interface

## Context

ADR-0014 already establishes the mandatory Core → Model Router → Provider Adapter boundary and requires Core to work with zero model adapters. The implementation must now make the security policy explicit. This ADR does not approve a new proxy or provider dependency.

## Decision proposed

The call path is:

**Core domain/application service → ModelRouter → ProviderAdapter → local or explicitly approved provider**

- Domain services depend only on a typed, provider-neutral ModelRouter interface.
- ModelRouter owns policy enforcement, provider selection, context assembly limits, timeout/cancellation, bounded retry, fallback policy, normalized errors and minimal audit metadata.
- ProviderAdapter owns provider-specific protocol and process/API details. It cannot authorize a domain operation or change Core policy.
- Core remains responsible for user/device/session/permission checks and for validating any side effect produced after inference. Model output is untrusted input.

## Mandatory request policy

1. **Allowlist:** only explicitly enabled provider IDs, model IDs, capabilities and operations may be selected. Unknown model/provider values are rejected. No provider may self-register or enable itself.
2. **Context budget:** enforce configured input/output token and byte limits before dispatch; reserve system-policy budget; truncate or summarize only by an explicit deterministic policy. Do not silently send full memory/history.
3. **PII redaction:** classify and redact/minimize personal data before any provider boundary. External egress is disabled by default and requires explicit policy/owner enablement. Redaction failures fail closed for external providers.
4. **Secrets exclusion:** credentials, API keys, private keys, bearer/session/recovery tokens, environment secrets and raw vault entries are never placed in prompts, traces, model-visible tool results or ordinary logs. Provider credentials are loaded only by the adapter from protected secret storage.
5. **Structured output:** use versioned schemas for structured operations; validate type, bounds, enum, provenance and schema version after provider response. Invalid output is rejected; free-form text is never an executable command.
6. **Timeout/retry:** every adapter call has a hard deadline and cancellation path. Retries are bounded, jittered and permitted only for idempotent inference requests. Side effects are not retried by the model adapter.
7. **Fallback:** fallback targets are explicit allowlisted policy, never implicit cloud fallback. A local provider failure returns unavailable unless an explicitly enabled alternate is permitted. Never silently switch data residency or privacy class.
8. **Audit:** record request ID, provider/model ID, policy decision, redaction outcome, context size/budget, latency, timeout/retry/fallback result and normalized status. Do not record raw prompts, completions, secrets or full personal memory by default.
9. **Authorization:** ModelRouter does not grant permissions. Core rechecks authorization and domain invariants before committing any model-assisted operation.

## Stage 1 behavior

- Core starts and passes deterministic tests with zero model adapters.
- Android local LLM is **off by default**. It may be enabled only as a separate device-local capability after resource, privacy and model-license checks; it cannot become a local Mother Core or perform server-authoritative operations offline.
- Optional local inference is routed through the same typed boundary and allowlist.
- No automatic model download, no cloud API fallback, no third-party router/proxy requirement.
- No approved adapter means the capability reports unavailable without preventing Core startup or non-LLM workflows.

## Alternatives

- Direct provider calls from domain services: rejected due to duplicated policy and lock-in.
- Generic reverse proxy as the Core boundary: rejected because a proxy alone does not own domain authorization, context policy or structured-result validation.
- Core-owned interface plus replaceable ProviderAdapters: proposed; aligns with ADR-0014 and preserves zero-model operation.

## Validation / acceptance

- Static dependency test forbids provider SDK imports from domain modules.
- Test allowlist denial, context overflow, PII redaction, secret sentinel exclusion, malformed structured output, timeout/cancellation, bounded retry, no-cloud-fallback and audit redaction.
- Test zero-adapter Core startup and domain operations.
- Test Android default-off configuration and prove no inference/network/model download occurs until explicitly enabled.

## Approval

No owner acceptance is recorded in this proposal. ADR-0014 remains the accepted boundary decision until this policy supplement is accepted.
