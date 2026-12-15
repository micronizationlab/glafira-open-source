# ADR-0031: pydantic-settings for typed Core configuration

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-01 AI Core

## Context and requirements

Mother Core configuration requires typed, validated settings with explicit source precedence and strict handling of secrets. Configuration must not leak credentials into logs or diagnostics.

## Decision

**Selected: pydantic-settings.** It is the selected configuration-settings library for Python Core. It does not replace Core-owned policy, authorization, secret custody or startup validation contracts. No dependency or implementation is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| pydantic-settings | Selected by owner |
| Ad hoc environment parsing | Not selected |
| Another settings framework | Not selected |

## Component and license evidence

- Upstream: https://github.com/pydantic/pydantic-settings
- Exact release/revision: not confirmed
- Direct/transitive licenses and notices: not confirmed
- Pydantic compatibility and configuration-source behavior: verify before integration

## Consequences

Settings become explicitly typed and validated; secret fields require redaction and must never be emitted in diagnostics.

## Validation and acceptance criteria

Specify precedence, invalid-value behavior, unknown-field policy, environment/file source handling, secret redaction, test isolation and deterministic defaults.

## Migration and exit strategy

Configuration schema and source precedence must remain documented and versionable; replacement must preserve validation and secret-handling behavior.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact version, provenance, license/notices and redaction evidence remain open.
- Implementation authorization: Not granted.
