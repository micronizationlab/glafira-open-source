# ADR-0030: Fabrikt Kotlin client contract generation

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-01 AI Core; Kotlin client contract generation boundary

## Context and requirements

The Kotlin client requires generated contract types/client bindings that remain aligned with the authoritative OpenAPI contract and do not move authorization or business policy into the client.

## Decision

**Selected: Fabrikt.** Use Fabrikt as the selected Kotlin OpenAPI client-generation tool. This decision is separate from TypeScript generation in ADR-0029. No generated source, dependency, manifest or build integration is authorized.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Fabrikt | Selected by owner |
| Hand-maintained duplicate DTOs | Not selected |
| Other Kotlin generators | Not selected |

## Component and license evidence

- Upstream: https://github.com/fabrikt-io/fabrikt
- Exact release/revision: not confirmed
- Direct/transitive licenses and notices: not confirmed
- Kotlin compiler/runtime compatibility: required evidence

## Consequences

Generated Kotlin types remain derived from the versioned API contract. They do not define permission checks, session authority, operation acceptance or server behavior.

## Validation and acceptance criteria

Verify nullable/optional fields, enums, sealed/discriminated representations, serialization compatibility, error models and deterministic output.

## Migration and exit strategy

Generator replacement must preserve wire compatibility and must not require a change to Mother Core authority semantics.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact version, provenance, license/notices and Kotlin compatibility remain open.
- Implementation authorization: Not granted.
