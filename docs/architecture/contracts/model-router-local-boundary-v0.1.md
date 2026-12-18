# Model Router local boundary v0.1

**Status:** documentation contract; no implementation approval.

## Authority and routing
- Model Router is not an authority. Mother Core remains the sole authority for Owner, Device, Session, Permission and Operation state.
- Core Lite is a dev/test harness only. Bridge is authenticated transport only.
- A local loopback endpoint is the only approved default operation boundary.
- No provider is connected by default. UI copy: **No provider connected**; **Local endpoint**; **Transport only**; **Egress blocked**.
- No silent cloud fallback, automatic provider substitution or hidden remote inference.

## External provider gate
External provider access requires explicit owner consent, a documented redaction boundary, and a separate ADR/owner decision before any enablement. Consent is scoped and revocable; absence, expiry or ambiguity means egress remains blocked.

## Data and privacy
- Prompts, model outputs, chat payloads, credentials and secrets must not enter logs or telemetry.
- Model output is not owner memory and cannot be stored as owner memory without explicit owner consent.
- No telemetry export by default. Local-first diagnostics must be redacted before any consented export.

## Unknowns — not selected here
Endpoint format, transport mechanism, provider adapter, token format and storage mechanism remain **UNKNOWN / NEEDS_OWNER_DECISION**. This document selects no runtime dependency or implementation mechanism.

## Non-goals
No second authority, dual-write, cloud fallback, Stage 1/Stage 2 mixing or implementation change.

**Rollback:** remove this documentation file.