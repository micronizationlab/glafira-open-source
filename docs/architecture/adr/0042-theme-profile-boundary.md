# ADR-0042: Theme Profile Boundary

- **Status:** Proposed — owner selection recorded 2026-12-15; platform evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Workstream:** WS-09 Client Applications & UI
- **Related candidate:** GLF-CAN-130

## Context and requirements

This owner-proposed glue contract describes a cross-platform presentation/integration boundary. It is not a third-party provider or implementation dependency. Android Compose/Material 3 and Desktop Tauri/React remain the selected platform foundations.

## Decision

**Selected: GLF-CAN-130 — Theme Profile Boundary.** The owner selected this project-owned contract for the design-system/client integration map. The contract does not authorize implementation, code changes, new dependencies or a change to Mother Core authority.

Define isolated base, personal/test, dark and high-contrast theme profiles over a shared token source. Personal/test palettes must never leak into public-facing UI. This is a project-owned architecture contract, not a theme provider selection.

## Alternatives considered

| Alternative | Decision |
|---|---|
| Project-owned Theme Profile Boundary contract | Selected by owner |
| Independent per-screen ad hoc behavior | Not selected |
| Client-side authority or implicit state inference | Rejected where applicable |

## Component and license evidence

- Type: project-owned architecture contract; no external provider selected
- Exact implementation/version: not applicable; implementation not authorized
- Project documentation license: Apache-2.0 project-level license; third-party asset/dependency audit remains separate

## Consequences

The contract creates a traceable design/behavior boundary without claiming runtime coverage. Any later implementation must preserve Core authority, platform-specific accessibility and explicit error semantics.

## Validation and acceptance criteria

Verify profile isolation, deterministic precedence, missing-token behavior, dark/high-contrast coverage and no personal-palette leakage across Android and Desktop. No WCAG conformance claim without rendered UI and assistive-technology evidence.

## Migration and exit strategy

Contract revisions must be versioned and mapped to affected platform surfaces. Existing accepted Core state, permission and operation semantics cannot be changed by a presentation-layer revision.

## Approval

- Owner decision: Selected — 2026-12-15.
- Conditions: platform-specific evidence and implementation review remain open.
- Implementation authorization: Not granted.
- GAP_CODE: Not assigned.
