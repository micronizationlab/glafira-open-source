# ADR-0045: Approval-to-Core Binding Contract

- **Status:** Proposed — owner selection recorded 2026-12-15; platform evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-09 Client Applications & UI
- **Related candidate:** GLF-CAN-133

## Context and requirements

This owner-proposed glue contract describes a cross-platform presentation/integration boundary. It is not a third-party provider or implementation dependency. Android Compose/Material 3 and Desktop Tauri/React remain the selected platform foundations.

## Decision

**Selected: GLF-CAN-133 — Approval-to-Core Binding Contract.** The owner selected this project-owned contract for the design-system/client integration map. The contract does not authorize implementation, code changes, new dependencies or a change to Mother Core authority.

Bind confirmation controls to the exact Core policy decision, operation identity, target, arguments and consequence. UI interaction alone never grants permission.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Project-owned Approval-to-Core Binding Contract contract | Selected by owner |
| Independent per-screen ad hoc behavior | Not selected |
| Client-side authority or implicit state inference | Rejected where applicable |

## Component and license evidence

- Type: project-owned architecture contract; no external provider selected
- Exact implementation/version: not applicable; implementation not authorized
- Project documentation license: Apache-2.0 project-level license; third-party asset/dependency audit remains separate

## Consequences

The contract creates a traceable design/behavior boundary without claiming runtime coverage. Any later implementation must preserve Core authority, platform-specific accessibility and explicit error semantics.

## Validation and acceptance criteria

Verify immutable binding between preview and submitted operation, stale/changed target rejection, replay resistance, explicit consent and server-side reauthorization. No client-side permission authority.

## Migration and exit strategy

Contract revisions must be versioned and mapped to affected platform surfaces. Existing accepted Core state, permission and operation semantics cannot be changed by a presentation-layer revision.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: platform-specific evidence and implementation review remain open.
- Implementation authorization: Not granted.
- GAP_CODE: Not assigned.
