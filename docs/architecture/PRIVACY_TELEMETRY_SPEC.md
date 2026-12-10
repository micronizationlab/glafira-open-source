# Privacy-Graded Telemetry Specification

**Status:** proposed privacy contract; implementation and legal review required. Default local diagnostics, redaction, manual export and opt-in remote telemetry are owner-approved by [ADR-0007 decision 40](adr/0007-core-server-bridge-security-release-decisions.md).
**Owner:** WS11 with WS06 and each product data owner.

## 1. Default

Operational telemetry must not collect prompts, model responses, memory contents, retrieved document text, file contents, credentials, tokens, encryption keys, private contact data or raw tool arguments by default. Content-bearing diagnostics are local-only unless the owner explicitly configures a remote destination.

## 2. Data classes

| Class | Examples | Default handling |
|---|---|---|
| T0 operational metadata | app version, OS family, coarse duration, exit code, component state | Local retention; remote only under explicit telemetry setting |
| T1 pseudonymous identifiers | rotating installation ID, task correlation ID, device alias | Local by default; remote only with purpose, retention and access controls |
| T2 sensitive metadata | model ID, memory count, tool name, resource use, endpoint category, security reason | Minimized and access-controlled; remote only after explicit policy/owner opt-in |
| T3 user content | prompts, responses, memory text, retrieved chunks, file names/content, tool arguments/results | Never by default; separate time-bounded diagnostic consent, preview and redaction required |
| T4 secrets/auth material | API keys, tokens, private keys, cookies, passwords, encryption key bytes | Prohibited from logs, telemetry, traces, crash reports and diagnostic bundles |

## 3. Required controls

- Separate local diagnostics from remote telemetry export.
- A model, plugin, server or feature flag cannot enable content capture; only the trusted settings/policy path can.
- T3 capture requires informed, time-bounded consent for a named purpose, preview of included categories and cancellation.
- Redact secrets as defense-in-depth; redaction is not permission to collect T4.
- Use allow-listed event schemas; never serialize arbitrary objects or full request/exception payloads.
- Prefer bounded enums, counters, durations and resource measurements over free-form strings.
- Use rotating identifiers; cross-product correlation requires an approved purpose.
- Define retention, deletion, access roles, encryption and export destination for every telemetry store.
- Support local export without automatic upload.
- Mother Console excludes private prompts and memory from operational views by default.
- Crash reporters/native backtraces must not include heap dumps or prompt/secret-bearing buffers by default.

## 4. Event envelope

Events contain schema version, event type, timestamp precision, product/component version, severity, stable reason/error code, optional rotating correlation ID, bounded numeric measurements, data classification and retention class. Free-form fields are prohibited unless explicitly allow-listed.

## 5. Acceptance tests

1. Seed unique synthetic prompt/response/secret strings and assert absence from logs, metrics, traces, crash breadcrumbs and default exports.
2. Capture network traffic in local-only mode; verify no telemetry or inference payload leaves the device.
3. Verify remote telemetry is off unless owner-configured.
4. Verify T3 export requires explicit consent, category preview and cancellation.
5. Verify T4 patterns are rejected and never persisted.
6. Verify retention expiry and deletion.
7. Verify Mother Console excludes private prompts/memory by default.
8. Verify schemas reject unknown free-form payload fields.

## 6. Ownership and open decisions

WS11 owns event schemas, collection/export controls and tests. WS06 owns identity, authorization, secret classification and diagnostic access. WS03 owns memory classification/deletion. WS07 transports only authorized classified events. WS08 owns durable retention and restore for telemetry stores.

Remote destination, retention periods, lawful basis, analytics/crash vendor and default local retention window require owner/legal decisions. No vendor or remote collection is approved here.

## 7. External model/provider data egress

This section governs inference/provider egress and is separate from telemetry export. The owner permits use of external AI models when doing so materially improves task quality, but that permission is bounded:

- Apply data classification and minimize each request to the information needed for the task. Prefer local/self-hosted processing for content that does not need external processing.
- Passwords, API keys, private keys, session tokens, recovery material and other critical credentials must never be sent to external models or providers.
- Personal, confidential, business-sensitive and regulated data require purpose limitation, minimization, applicable consent/legal basis, provider terms review and the configured owner policy before egress.
- A provider/model choice is not itself permission to disclose data. Routing must record the policy decision, data class, provider identity, purpose and minimized request metadata without logging raw prompt content.
- New categories of data sharing, new provider permissions or expanded connector scopes require owner approval. Do not silently fall back to an external provider when local inference is unavailable.
- The user/owner must be able to enforce local-only mode and inspect the active provider/data-sharing policy.

These rules do not relax the T3/T4 telemetry restrictions above: external inference payloads are not telemetry, but secrets remain prohibited and content logging remains disabled by default.
\n\n## Owner-approved retention and logging controls (ADR-0008)\n\n- Diagnostic logs: 30-day default; debug/trace: 7 days; crash reports: 14–30 days; security/audit metadata: longer class-specific retention without sensitive payloads, with exact durations set by reviewed policy.\n- Redaction of secrets, credentials, VPN keys, PII and personal message content is enforced inside the logging pipeline and covered by negative tests.\n- Logs are local and encrypted at rest. Manual export requires owner action; remote transfer is opt-in.\n- Tool/agent logs store metadata and hashes by default. Full payload capture is a temporary, visible debug session with redaction and automatic expiry (1–4 hours).\n- Conversation history is retained until owner deletion. Manual encrypted archive/export is supported as a separate operation; archived conversations are not automatically placed in model context.\n- These are accepted requirements, not a claim that redaction, encryption or retention enforcement is already implemented.