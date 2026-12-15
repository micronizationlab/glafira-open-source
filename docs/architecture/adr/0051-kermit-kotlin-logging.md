# ADR-0051: Kermit for Kotlin client logging

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-11 Observability & Quality

## Context and requirements

Kotlin client diagnostics require a consistent logging facade that can route to platform-appropriate sinks while respecting the project-wide redaction, retention and consent rules. Client logging is not an authority or audit source for accepted operations.

## Decision

**Selected: Kermit.** Use Kermit as the selected Kotlin logging facade for scoped Android/Kotlin client diagnostics. It complements the OpenTelemetry/structlog and Rust tracing selections; it does not select a telemetry backend or authorize unrestricted event export.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Kermit | Selected by owner |
| Timber | Not selected |
| Platform logging without a shared facade | Not selected as the chosen project abstraction |

## Component and license evidence

- Upstream: https://github.com/touchlab/Kermit
- Exact release/revision and license/notices: not confirmed
- Android platform sink behavior, redaction/filtering and release-build behavior: evidence required

## Consequences

Kotlin logs must use typed, privacy-safe fields. Sensitive values must be redacted before they reach platform sinks; debug logging must not become silently enabled in release builds.

## Validation and acceptance criteria

Verify release/debug configuration, secret and PII redaction, exception sanitization, log-level filtering, bounded retention, export consent, platform sink behavior and no capture of message content, prompts, tokens or private keys.

## Migration and exit strategy

The logging facade can be replaced without changing Core authority, operation semantics or the privacy contract. Event names and redaction rules remain documented independently of the library.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact release, provenance, license/notices and platform behavior remain open.
- Implementation authorization: Not granted.
