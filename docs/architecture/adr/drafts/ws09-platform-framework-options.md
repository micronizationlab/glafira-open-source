# ADR draft — WS-09 platform framework options

- **Status:** Proposed — owner decision outstanding
- **Date:** 2026-12-15
- **Related workstream:** WS-09 Client Applications & UI; WBS 09.01–09.04
- **Related decisions:** ADR-0002, ADR-0010, ADR-0022; GLF-BLK-008–014; GLF-CAN-083–084

> This is a decision proposal, not a framework selection. Existing Android Compose/Material 3 and Windows Desktop Tauri/React foundations remain registered and are not reopened by this ADR.

## Context and scope

WS-09 has an unresolved platform-framework coverage gap for capabilities beyond the already registered Android and Windows Desktop foundations. Open questions include whether to share UI implementation across platforms, how to approach a future iOS client, and whether any alternative framework is justified for Windows Agent or other client surfaces.

The registry lists Compose Multiplatform (GLF-CAN-083) and Flutter (GLF-CAN-084) as CANDIDATE. Neither is selected. iOS has no registered framework block. The existence of a candidate or this ADR does not authorize a platform, delivery commitment, dependency, or implementation.

## Decision

**Proposed; no option selected.** The owner will decide whether any additional framework is needed and, if so, which platform scope it covers.

Options for comparison only:

1. **Keep platform-native foundations** — retain Android Jetpack Compose and Windows Desktop Tauri/React; evaluate a native iOS approach separately only if iOS is brought into scope.
2. **Compose Multiplatform** — candidate for shared Kotlin UI across supported targets; evaluate target support, maturity, accessibility, packaging and platform-specific escape hatches.
3. **Flutter** — candidate cross-platform UI framework; evaluate Dart adoption, embedding/integration constraints, accessibility, packaging and long-term maintenance.
4. **Native iOS UI** — evaluate SwiftUI and/or UIKit as an iOS-specific approach if an iOS client is authorized; no choice between them is made here.
5. **Defer additional framework selection** — keep current registered Android/Desktop foundations and leave other platform decisions open.

No alternative is preferred or selected by this draft. Compose Multiplatform and Flutter remain CANDIDATE.

## Comparison framework

| Criterion | Native foundations | Compose Multiplatform | Flutter | Native iOS | Defer |
|---|---|---|---|---|---|
| Existing Android baseline | Preserves accepted Compose baseline | Prove interoperability and migration boundary | Separate UI stack; integration cost to assess | Not applicable | Preserves baseline |
| Windows Desktop | Preserves Tauri/React | Verify Windows target support and packaging | Verify desktop support and packaging | Not applicable | No change |
| iOS | Requires separate iOS decision | Verify UI/API coverage and native integration | Verify iOS behavior and native integration | Native platform fit; evaluate SwiftUI/UIKit | Remains out of scope |
| Shared UI | Limited across current stacks | Potential shared Kotlin UI | Potential shared Dart UI | Platform-specific | No new shared UI |
| Accessibility | Verify per platform stack | Verify semantics and assistive technology per target | Verify semantics and assistive technology per target | Verify VoiceOver and platform conventions | Existing scope only |
| Performance/resources | Measure each current client | Benchmark runtime and package size per target | Benchmark runtime, startup, memory and package size | Measure on supported iOS devices | No additional runtime |
| Maintenance / skills | Multiple stacks remain | Kotlin plus platform-specific code | Dart framework and platform bridges | Swift/iOS expertise | Lowest immediate change |
| License / supply chain | Existing artifacts require ongoing audit | Verify exact artifacts and transitive licenses | Verify exact artifacts and transitive licenses | Platform terms and third-party packages | No new dependency |

This table defines evidence questions; it does not score or rank alternatives.

## Required evidence

Before an owner selection:

- Publish exact upstream repositories, versions/revisions, platform support matrices and lifecycle/maintenance evidence for each concrete option.
- Verify licenses, notices, transitive dependencies, binary redistribution terms and platform-specific asset obligations.
- Any proof-of-concept requires separate implementation authorization; this ADR itself authorizes no code.
- Define accessibility tests for keyboard, screen readers, focus order, text scaling, contrast and reduced motion on every target under consideration.
- Compare startup, memory, CPU/GPU, package size, update size, offline behavior and native integration on representative hardware.
- Demonstrate platform-specific capabilities, deep links, notifications, secure storage, lifecycle, background work and accessibility APIs.
- Document migration/exit cost and how existing Android Compose and Desktop Tauri/React clients remain unaffected.

## Consequences

### Positive

- Makes platform scope and framework trade-offs explicit without silently promoting candidates.
- Preserves existing registered Android/Desktop foundations while leaving future platform choices owner-controlled.

### Negative / trade-offs

- Cross-platform sharing may reduce duplicated UI work but can add framework/runtime, integration and platform-specific maintenance costs.
- Keeping native foundations may preserve platform fit while retaining multiple implementation stacks.
- Deferring avoids premature dependency selection but leaves the framework coverage gap open.

### Security, privacy and accessibility

Any selected framework must preserve Core-authoritative permissions, authenticated Bridge boundaries, platform secure-storage contracts and explicit consent. UI framework choice cannot grant client-side authority. Accessibility evidence is required per target and cannot be inferred from framework claims.

### Performance, resource use and cost

No benchmark results are asserted. Comparable measurements are required before selection.

## Validation and acceptance criteria

A future owner decision must identify exact platform scope, selected approach (if any), rejected alternatives and rationale, pinned artifact/version evidence, license review, accessibility results, representative performance results and migration/exit strategy.

## Migration and exit strategy

No migration is authorized. Any future framework adoption must preserve existing Android and Desktop contracts, data boundaries, navigation/deep-link behavior, accessibility semantics and release/update boundaries. Rollback must leave existing clients usable.

## Approval

- Owner decision: **Outstanding — no framework selected.**
- Decision date: Pending.
- Conditions: Existing Android Compose/Material 3 and Windows Tauri/React foundations remain unchanged. No new dependency, platform scope, code or implementation is authorized by this Proposed ADR.
