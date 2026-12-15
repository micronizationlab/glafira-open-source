# ADR-0038: QR code libraries for enrollment presentation

- **Status:** Proposed — owner selection recorded 2026-12-15; security and artifact evidence remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-07 Device Bridge & Network

## Context and requirements

Device enrollment uses a short-lived challenge and explicit owner approval. QR presentation is a transport for the enrollment payload, not an authentication factor or a source of authority. QR contents must not contain reusable secrets or long-lived credentials.

## Decision

**Selected:** Python qrcode for Python-side QR generation and qrcode.react for React-side QR rendering. These are selected presentation libraries for the respective client surfaces. They do not alter the enrollment challenge, pairing trust or owner approval protocol. No dependency or implementation is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Python qrcode | Selected for Python-side QR generation |
| qrcode.react | Selected for React-side QR rendering |
| Other QR libraries | Not selected |

## Component and license evidence

- Python upstream: https://github.com/lincolnloop/python-qrcode
- React upstream: https://github.com/zpao/qrcode.react
- Exact releases, licenses and transitive notices: not confirmed

## Consequences

QR payloads must be one-time, expiring, scoped and non-reusable. Secret material must not be logged, persisted as a reusable bearer credential or exposed to model context.

## Validation and acceptance criteria

Verify payload bounds, encoding, scanner compatibility, error correction, expiry, one-time challenge semantics, tampering behavior and accessibility fallback for manual pairing.

## Migration and exit strategy

QR presentation libraries can be replaced without changing the enrollment wire contract or trust ceremony.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact artifact, release, license/notices and platform behavior remain open.
- Implementation authorization: Not granted.
