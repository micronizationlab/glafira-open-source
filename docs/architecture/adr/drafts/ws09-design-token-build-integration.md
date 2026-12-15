# ADR draft — WS-09 design-token build integration

- **Status:** Proposed — owner selection recorded 2026-12-15; build integration evidence remains
- **Date:** 2026-12-15
- **Related workstream:** WS-09 Client Applications & UI; WBS 09.05 Design system
- **Related artifacts:** GLF-UI-002, GLF-UI-008; GLF-CAN-052 Style Dictionary

> This ADR compares token transformation and platform-binding approaches. It does not select Style Dictionary or another compiler, and it does not authorize build integration or code changes.

## Context and scope

The repository contains an owner-approved design-token source and schema (docs/design/tokens.json and docs/design/tokens.schema.json) with validation tooling. This is a starter scaffold, not a complete multi-platform token pipeline. The open gap includes deterministic transformation, generated outputs, platform bindings, drift detection and theme coverage, including dark-theme mappings.

Style Dictionary (GLF-CAN-052) is a CANDIDATE, not a selected dependency. No compiler or generator is registered for this capability.

## Decision

**Proposed; no tool or implementation approach selected.** The owner will decide whether a token compiler is needed and which approach, if any, should be adopted.

Options for comparison:

1. **Style Dictionary (GLF-CAN-052)** — candidate token transformation/build tool. Exact release, plugin requirements, output formats and transitive dependencies require verification.
2. **Project-owned minimal transformer** — a narrowly scoped deterministic generator using the existing token schema/source; project maintenance and correctness burden remain with GLAFIRA.
3. **Platform-native/manual bindings** — maintain explicit platform token bindings without a shared compiler; assess drift and review burden.
4. **Defer / retain current scaffold** — keep current source/schema/validation as documentation and validation only, without generated platform outputs.

No option is preferred or selected. No new dependency or generated artifact is authorized.

## Required token pipeline contract

Any future approach must preserve:

- One reviewed semantic source of truth, with explicit schema/versioning.
- Deterministic output from identical source and tool versions.
- Stable semantic token names independent of platform-specific output syntax.
- Explicit mapping for color, typography, spacing, radius, elevation, motion and component-level semantic states where present.
- Separate light/dark theme values and explicit fallback behavior; missing values must not silently inherit arbitrary platform defaults.
- Platform outputs that are generated or validated reproducibly and checked for drift.
- Contrast validation that distinguishes token-fixture checks from rendered-product accessibility conformance.
- Provenance for generated files, including generator version/configuration and source revision.
- No runtime dependency requirement unless separately justified; build-time tooling and runtime packages must be evaluated separately.

## Alternatives comparison

| Criterion | Style Dictionary | Project-owned transformer | Platform-native/manual bindings | Defer |
|---|---|---|---|---|
| Existing token source | Map schema and transform formats | Target current schema directly | Bind each platform explicitly | Retain current source |
| Determinism | Verify exact version/config/plugins | Design and test explicitly | Depends on review discipline | No generated output |
| Multi-platform output | Evaluate formats and custom transforms | Tailored outputs; project-owned burden | Native formats; duplicated mapping | No bindings added |
| Schema validation | Integration with current schema must be proven | Can reuse existing validator/schema | Existing validation remains separate | Existing validation only |
| Drift detection | Add generated-file/check mode as needed | Implement explicit drift check | Requires cross-platform comparison | No generated drift surface |
| Maintenance | Upstream and plugin lifecycle | Internal ownership and tests | Manual maintenance | Lowest immediate effort |
| Supply-chain/license | Verify exact version and dependency tree | Verify project implementation and build environment | Platform toolchain terms | No new tool |

No performance, compatibility, license or maintenance conclusions are asserted without evidence for a pinned version and representative build.

## Required evidence

Before owner selection:

- Exact upstream repository, release, license, maintenance activity and transitive dependency tree for Style Dictionary.
- Proof that the current token schema can be represented without loss or undocumented extensions.
- A deterministic fixture covering all token categories and both light/dark themes.
- Output comparison for Android Compose and Windows Desktop CSS/TypeScript, or other explicitly owner-approved targets; no target is assumed selected by this ADR.
- Tests for missing tokens, duplicate names, invalid types, unsupported values, contrast fixture regressions and generated-output drift.
- Build-time, CI-time and maintenance-cost measurements.
- A clear regeneration/review process and rollback path for generated outputs.

## Consequences

### Positive

- Establishes a reproducible route from semantic design tokens to platform bindings.
- Makes theme completeness and generated-output drift auditable.

### Negative / trade-offs

- A dedicated tool adds a supply-chain and maintenance surface.
- A project-owned transformer transfers correctness and compatibility responsibility to the project.
- Manual bindings reduce tooling but increase drift and review risk.
- Deferring leaves the current scaffold incomplete as a platform build integration.

### Security and privacy

The token pipeline must not ingest secrets or owner data. Build tooling must run with least privilege and pinned inputs; generated assets and notices must be tracked.

### Accessibility and platform behavior

Token contrast fixtures do not prove rendered UI conformance. Each platform binding requires rendered accessibility verification, including contrast, text scaling, focus and reduced-motion behavior.

### Performance, resource use and cost

Prefer build-time transformation over runtime token parsing unless evidence supports another design. Measure build duration and generated artifact size; no runtime performance claims are made.

## Validation and acceptance criteria

A future decision must identify the chosen approach, exact versions/revisions and licenses, deterministic fixture results, target platform outputs, theme coverage, drift checks, build impact and rollback method.

## Migration and exit strategy

Keep the semantic token source independent of any generator-specific format. Generated outputs must be reproducible and disposable. Replacing a generator must not require changing semantic token names or application-facing contracts.

## Approval

- Owner decision: **Outstanding — no compiler/build approach selected.**
- Decision date: Pending.
- Conditions: Style Dictionary remains CANDIDATE. No dependency, manifest, lockfile, build workflow, generated platform binding or code change is authorized by this Proposed ADR.

## Owner decision addendum — 2026-12-15

The owner selected **Style Dictionary (GLF-CAN-052)**. This supersedes earlier statements in this draft that no compiler was selected. The selection is limited to the token transformation/build tooling direction. Exact release, configuration, output determinism, license/transitive notices and platform-binding evidence remain gates. Token build integration is not implemented and is not authorized by this ADR. No code or dependency change is authorized.
