# ADR-0043: Semantic Status Projection

- **Status:** Proposed — owner selection recorded 2026-12-15; platform evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-09 Client Applications & UI
- **Related candidate:** GLF-CAN-131

## Context and requirements

This owner-proposed glue contract describes a cross-platform presentation/integration boundary. It is not a third-party provider or implementation dependency. Android Compose/Material 3 and Desktop Tauri/React remain the selected platform foundations.

## Decision

**Selected: GLF-CAN-131 — Semantic Status Projection.** The owner selected this project-owned contract for the design-system/client integration map. The contract does not authorize implementation, code changes, new dependencies or a change to Mother Core authority.

Project authoritative Mother Core states into consistent text labels, icons and semantic color roles across Android and Desktop. Presentation must not create, infer or alter authority.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Project-owned Semantic Status Projection contract | Selected by owner |
| Independent per-screen ad hoc behavior | Not selected |
| Client-side authority or implicit state inference | Rejected where applicable |

## Component and license evidence

- Type: project-owned architecture contract; no external provider selected
- Exact implementation/version: not applicable; implementation not authorized
- Project documentation license: Apache-2.0 project-level license; third-party asset/dependency audit remains separate

## Consequences

The contract creates a traceable design/behavior boundary without claiming runtime coverage. Any later implementation must preserve Core authority, platform-specific accessibility and explicit error semantics.

## Validation and acceptance criteria

Verify every surfaced state maps to a canonical Core state; include text labels and non-color cues; prove unknown states fail safely and platform renderings remain semantically equivalent.

## Migration and exit strategy

Contract revisions must be versioned and mapped to affected platform surfaces. Existing accepted Core state, permission and operation semantics cannot be changed by a presentation-layer revision.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: platform-specific evidence and implementation review remain open.
- Implementation authorization: Not granted.
- GAP_CODE: Not assigned.
