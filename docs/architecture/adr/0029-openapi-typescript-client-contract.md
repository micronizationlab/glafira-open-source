# ADR-0029: TypeScript OpenAPI client contract generation

- **Status:** Proposed — owner selection recorded 2026-12-15; evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-01 AI Core; client contract generation boundary shared with WS-09

## Context and requirements

The TypeScript client needs generated API types from the authoritative OpenAPI contract. Generated types must not become a second source of truth or alter Core authorization semantics.

## Decision

**Selected: openapi-typescript.** Use it as the selected TypeScript OpenAPI type-generation tool. Fabrikt is a separate Kotlin client-generation decision recorded in ADR-0030. No generated source, dependency, manifest or build integration is authorized by this ADR.

## Alternatives considered

| Alternative | Decision |
|---|---|
| openapi-typescript | Selected by owner |
| Hand-maintained duplicate API types | Not selected |
| Other generators | Not selected |

## Component and license evidence

- Upstream: https://github.com/openapi-ts/openapi-typescript
- Exact release/revision: not confirmed
- Direct/transitive licenses and notices: not confirmed
- Generated compatibility, schema edge cases and maintenance evidence: required before integration

## Consequences

The OpenAPI contract remains authoritative; generated TS types are derived artifacts. Generator configuration and generated output must be reproducible and reviewable.

## Validation and acceptance criteria

Verify nullable/optional fields, discriminated unions, enums, error responses, schema evolution and deterministic generation against representative Contracts v1 schemas.

## Migration and exit strategy

Regenerate from the versioned OpenAPI source; replacing the generator must not change API semantics or authorization.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: exact version, provenance, license/notices and generated-output evidence remain open.
- Implementation authorization: Not granted.
