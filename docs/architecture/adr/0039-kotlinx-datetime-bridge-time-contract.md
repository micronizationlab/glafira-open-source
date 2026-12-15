# ADR-0039: kotlinx-datetime for Kotlin Bridge time representation

- **Status:** Proposed — owner selection recorded 2026-12-15; compatibility evidence remains
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-07 Device Bridge & Network

## Context and requirements

Bridge contracts need stable date/time representations across Kotlin clients and Python Core. Time-zone handling, instants and local calendar values must be explicit; serialization must not depend on device locale or default time zone.

## Decision

**Selected: kotlinx-datetime.** Use kotlinx-datetime as the selected Kotlin date/time representation library for the scoped Bridge contract. It does not select a wire format by itself and does not change server authority or timestamp semantics. No dependency or implementation is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| kotlinx-datetime | Selected by owner |
| Platform-only date/time APIs | Not selected as the shared contract abstraction |
| Custom date/time representation | Rejected |

## Component and license evidence

- Upstream: https://github.com/Kotlin/kotlinx-datetime
- License metadata: Apache-2.0; exact artifact/release and notices require verification
- Kotlin compiler/runtime compatibility and serialization behavior: evidence required

## Consequences

The contract must distinguish UTC instants from local dates/times and explicit time zones. Client locale and wall-clock changes cannot rewrite authoritative event timestamps.

## Validation and acceptance criteria

Verify UTC normalization, offset handling, daylight-saving transitions, invalid zone IDs, precision/truncation, serialization round-trips, clock skew and compatibility with Python Core contract representations.

## Migration and exit strategy

Wire representation remains versioned and independent of Kotlin API types. Replacing the library must preserve serialized contract compatibility.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact release, provenance, license/notices and cross-runtime serialization evidence remain open.
- Implementation authorization: Not granted.
