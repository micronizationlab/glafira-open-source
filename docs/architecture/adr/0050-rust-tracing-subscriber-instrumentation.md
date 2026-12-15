# ADR-0050: tracing and tracing-subscriber for Rust instrumentation

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-11 Observability & Quality

## Context and requirements

Rust-owned Desktop/native components need structured diagnostic instrumentation that can correlate with the project-wide observability contract. Instrumentation must not capture secrets, conversation content or unrestricted tool payloads.

## Decision

**Selected: tracing + tracing-subscriber.** Use the Rust tracing ecosystem as the selected structured instrumentation/subscriber pair for Rust components. This complements, and does not replace, the selected OpenTelemetry SDK and structlog direction in GLF-BLK-045. No exporter/backend is selected by this ADR.

## Alternatives considered

| Alternative | Decision |
|---|---|
| tracing + tracing-subscriber | Selected by owner |
| Timber | Not selected |
| Prometheus/Grafana/Loki stack | Not selected |
| Ad hoc unstructured println logging | Not selected |

## Component and license evidence

- Upstream: https://github.com/tokio-rs/tracing
- Exact releases/features and direct/transitive notices: not confirmed
- Subscriber filtering, redaction hooks and interoperability with the project correlation model: evidence required

## Consequences

Rust diagnostics use structured spans/events with explicit field allowlists. Redaction must occur before serialization/export and must follow the GLF-BLK-045 privacy contract.

## Validation and acceptance criteria

Verify secret/PII redaction, deny-by-default fields, span correlation, bounded cardinality, subscriber filtering, async context propagation, retention/export controls and absence of message/prompt/tool payload capture.

## Migration and exit strategy

Instrumentation fields and correlation semantics must remain documented and backend-neutral. Replacing the subscriber must not change privacy or event semantics.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact crate versions, features, license/notices and redaction/interoperability evidence remain open.
- Implementation authorization: Not granted.
