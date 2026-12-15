# WS-09 — Client Applications & UI: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 09 — Client Applications & UI
- **WBS packages:** 09.01–09.07 ([SUBPROJECTS.md](../../../SUBPROJECTS.md)).
- **Registry-local grouping IDs:** 09.01–09.39 (labels used only inside `BLOCK_REGISTRY.md`; they are not the WBS package IDs).
- **Scope:** Android/Desktop clients, UI foundations, design system, shared client logic, accessibility and platform UX.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0002](../../architecture/adr/README.md), [ADR-0010](../../architecture/adr/README.md), [ADR-0011](../../architecture/adr/README.md), [ADR-0015](../../architecture/adr/README.md), [ADR-0022](../../architecture/adr/README.md), [ADR-0023](../../architecture/adr/README.md), [ADR-0024](../../architecture/adr/README.md), [ADR-0042–0049](../../architecture/adr/README.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-003](../BLOCK_REGISTRY.md) | Tauri | **REGISTERED** | 0010, 0011, 0015 |
| [GLF-BLK-004](../BLOCK_REGISTRY.md) | React + TypeScript | **REGISTERED** | 0010, 0011 |
| [GLF-BLK-008](../BLOCK_REGISTRY.md) | Kotlin | **REGISTERED** | 0002, 0022 |
| [GLF-BLK-009](../BLOCK_REGISTRY.md) | Jetpack Compose UI | **REGISTERED** | 0022 |
| [GLF-BLK-010](../BLOCK_REGISTRY.md) | Material 3 | **REGISTERED** | 0022 |
| [GLF-BLK-011](../BLOCK_REGISTRY.md) | Navigation Compose | **REGISTERED** | 0022 |
| [GLF-BLK-012](../BLOCK_REGISTRY.md) | Activity Compose | **REGISTERED** | 0022 |
| [GLF-BLK-013](../BLOCK_REGISTRY.md) | Lifecycle Runtime Compose | **REGISTERED** | 0022 |
| [GLF-BLK-014](../BLOCK_REGISTRY.md) | AndroidX Lifecycle ViewModel | **REGISTERED** | 0022 |
| [GLF-BLK-065](../BLOCK_REGISTRY.md) | Style Dictionary token transformation | **REGISTERED — build integration not implemented** | WS09 token ADR owner addendum |
| [GLF-BLK-066](../BLOCK_REGISTRY.md) | Inter typography family | **REGISTERED — asset evidence pending** | WS09 font/icon ADR owner addendum |
| [GLF-BLK-067](../BLOCK_REGISTRY.md) | JetBrains Mono typography family | **REGISTERED — asset evidence pending** | WS09 font/icon ADR owner addendum |
| [GLF-BLK-068](../BLOCK_REGISTRY.md) | Lucide icon family | **REGISTERED — asset evidence pending** | WS09 font/icon ADR owner addendum |
| [GLF-BLK-069](../BLOCK_REGISTRY.md) | Theme Profile Boundary | **REGISTERED — implementation not authorized** | 0042 |
| [GLF-BLK-070](../BLOCK_REGISTRY.md) | Semantic Status Projection | **REGISTERED — implementation not authorized** | 0043 |
| [GLF-BLK-071](../BLOCK_REGISTRY.md) | Operation Lifecycle Presentation Adapter | **REGISTERED — implementation not authorized** | 0044 |
| [GLF-BLK-072](../BLOCK_REGISTRY.md) | Approval-to-Core Binding Contract | **REGISTERED — implementation not authorized** | 0045 |
| [GLF-BLK-073](../BLOCK_REGISTRY.md) | Cross-platform Token Binding Contract | **REGISTERED — implementation not authorized** | 0046 |
| [GLF-BLK-074](../BLOCK_REGISTRY.md) | Accessibility Evidence Matrix | **REGISTERED — implementation not authorized** | 0047 |
| [GLF-BLK-075](../BLOCK_REGISTRY.md) | Error & Recovery Presentation Contract | **REGISTERED — implementation not authorized** | 0048 |
| [GLF-BLK-076](../BLOCK_REGISTRY.md) | Localization & Dynamic Layout Contract | **REGISTERED — implementation not authorized** | 0049 |

## Open coverage gaps — 0 NEEDS_ADR / 4 GAP

The canonical WS-09 coverage row in [BLOCK_REGISTRY.md](../BLOCK_REGISTRY.md) records **21 REGISTERED, 0 NEEDS_ADR, 33 CANDIDATE and 4 GAP**. GLF-BLK-030 is a cross-workstream dependency only and is excluded from WS-09 status counts; it is counted once under WS-12. The four entries below remain coverage gaps; they are not GLF-BLK records and are not reclassified as NEEDS_ADR. GAP 1–3 now have separate Proposed ADR drafts under review. GAP 4 remains an implementation gap pending a separate owner decision.

| Coverage gap (no GLF-BLK ID assigned) | Registry classification | Current traceability / boundary |
|---|---|---|
| **GAP 1 — Platform-framework decisions** | **GAP**; related candidates remain CANDIDATE | [Proposed ADR draft — platform framework options](../../architecture/adr/drafts/ws09-platform-framework-options.md). GLF-CAN-083 Compose Multiplatform and GLF-CAN-084 Flutter remain CANDIDATE. The existing Android Compose/Material 3 and Windows Tauri/React foundations are not reopened. iOS framework approach remains undecided and outside current delivery authorization. |
| **GAP 2 — Design-token compiler / token build integration** | **GAP**; Style Dictionary family selected, GLF-CAN-052 remains CANDIDATE pending exact artifact evidence | [Proposed ADR draft — design-token build integration](../../architecture/adr/drafts/ws09-design-token-build-integration.md). Owner selected Style Dictionary in the 2026-12-15 addendum; exact release, provenance, license/notices, deterministic output and platform-binding evidence remain open. Integration is not implemented or authorized. |
| **GAP 3 — Font and icon package selection** | **GAP**; Inter, JetBrains Mono and Lucide families selected; artifact rows remain CANDIDATE | [Proposed ADR draft — font and icon package options](../../architecture/adr/drafts/ws09-font-and-icon-package-options.md). Owner selected Inter, JetBrains Mono and Lucide in the 2026-12-15 addendum; exact font files, package releases, provenance, redistribution terms, notices, glyph coverage and platform rendering evidence remain open. Tabler and Phosphor remain unselected. |
| **GAP 4 — Per-platform component implementation** | **GAP**; implementation coverage gap | GLF-UI-009 and GLF-UI-011 are proposals/contracts, not proof of runtime implementation on each platform. Implementation timing and authorization remain with the owner; no code is authorized by this map. |

These four entries remain counted only in GAP as outstanding implementation/evidence coverage. The owner-selected capability and contract records are separately REGISTERED; the corresponding catalogue rows remain CANDIDATE. No GAP_CODE is assigned.

## Cross-workstream registered coverage

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-030](../BLOCK_REGISTRY.md) | Signed Tauri updater path (owned and counted by WS12; referenced here as a dependency only) | **REGISTERED — cross-reference, excluded from WS-09 count** | [ADR-0024](../../architecture/adr/README.md) |

## Design/UI artifacts

[GLF-UI-001–011](../BLOCK_REGISTRY.md#i-designui-block-and-artifact-register) are inventoried in section I of the canonical Block Registry. Their per-item statuses (including UNVERIFIED and CANDIDATE) are preserved there; this WS09 sheet does not reclassify them.

## WBS-to-registry crosswalk

The WBS package IDs below are from [SUBPROJECTS.md](../../../SUBPROJECTS.md); registry-local grouping IDs in BLOCK_REGISTRY are a separate namespace.

| WBS package | Current registry traceability | Status / boundary |
|---|---|---|
| **09.01 Android** | GLF-BLK-008–014; GLF-CAN-072, 114, 121 | Registered Android UI foundation; candidates remain unselected. |
| **09.02 Windows Desktop Hub** | GLF-BLK-003–004; GLF-BLK-030 (cross-workstream WS12 updater); GLF-CAN-045, 116–120 | Tauri/React foundation is registered; updater is registered under WS12; UI plugins remain candidates. |
| **09.03 Windows Agent** | No separate WS09 block ID is assigned in the current block table. | Per-platform component implementation remains **GAP**; implementation timing and authorization remain with the owner. |
| **09.04 iOS** | No iOS framework block is registered in WS09. | Platform framework remains undecided and is tracked in the Proposed WS-09 platform-framework ADR; iOS is outside current delivery authorization. |
| **09.05 Design system** | GLF-UI-001–011 (Block Registry section I); GLF-CAN-046–054, 116 | Existing artifacts retain their individual UNVERIFIED/CANDIDATE statuses; selected font/icon family records remain CANDIDATE pending exact assets and license evidence, while token build integration remains GAP 2 as described above. |
| **09.06 Shared client logic** | GLF-CAN-072 kotlinx.serialization; GLF-BLK-004/008 as platform-specific foundations | Shared serialization/framework selection remains open; no shared client dependency is selected. |
| **09.07 Repository/build foundations** | No separate WS09 UI runtime block is assigned. | Build governance remains cross-workstream; no build dependency or runtime capability is selected here. |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-130](../BLOCK_REGISTRY.md) | Theme Profile Boundary | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-069** |
| [GLF-CAN-131](../BLOCK_REGISTRY.md) | Semantic Status Projection | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-070** |
| [GLF-CAN-132](../BLOCK_REGISTRY.md) | Operation Lifecycle Presentation Adapter | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-071** |
| [GLF-CAN-133](../BLOCK_REGISTRY.md) | Approval-to-Core Binding Contract | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-072** |
| [GLF-CAN-134](../BLOCK_REGISTRY.md) | Cross-platform Token Binding Contract | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-073** |
| [GLF-CAN-135](../BLOCK_REGISTRY.md) | Accessibility Evidence Matrix | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-074** |
| [GLF-CAN-136](../BLOCK_REGISTRY.md) | Error & Recovery Presentation Contract | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-075** |
| [GLF-CAN-137](../BLOCK_REGISTRY.md) | Localization & Dynamic Layout Contract | **CANDIDATE — selected contract; separate REGISTERED block GLF-BLK-076** |
| [GLF-CAN-045](../BLOCK_REGISTRY.md) | Tauri window-state plugin | **CANDIDATE** |
| [GLF-CAN-046](../BLOCK_REGISTRY.md) | Radix UI | **CANDIDATE** |
| [GLF-CAN-047](../BLOCK_REGISTRY.md) | shadcn/ui | **CANDIDATE** |
| [GLF-CAN-048](../BLOCK_REGISTRY.md) | Tailwind CSS | **CANDIDATE** |
| [GLF-CAN-049](../BLOCK_REGISTRY.md) | Lucide | **CANDIDATE — selected family; exact asset/release/license evidence pending** |
| [GLF-CAN-050](../BLOCK_REGISTRY.md) | Tabler Icons | **CANDIDATE** |
| [GLF-CAN-051](../BLOCK_REGISTRY.md) | Phosphor Icons | **CANDIDATE** |
| [GLF-CAN-052](../BLOCK_REGISTRY.md) | Style Dictionary | **CANDIDATE — selected family; exact release/license evidence pending** |
| [GLF-CAN-053](../BLOCK_REGISTRY.md) | Inter font | **CANDIDATE — selected family; exact asset/license evidence pending** |
| [GLF-CAN-054](../BLOCK_REGISTRY.md) | JetBrains Mono | **CANDIDATE — selected family; exact asset/license evidence pending** |
| [GLF-CAN-055](../BLOCK_REGISTRY.md) | Vico | **CANDIDATE** |
| [GLF-CAN-056](../BLOCK_REGISTRY.md) | Recharts | **CANDIDATE** |
| [GLF-CAN-057](../BLOCK_REGISTRY.md) | Chart.js | **CANDIDATE** |
| [GLF-CAN-058](../BLOCK_REGISTRY.md) | TanStack Table | **CANDIDATE** |
| [GLF-CAN-072](../BLOCK_REGISTRY.md) | kotlinx.serialization | **CANDIDATE** |
| [GLF-CAN-083](../BLOCK_REGISTRY.md) | Compose Multiplatform | **CANDIDATE** |
| [GLF-CAN-084](../BLOCK_REGISTRY.md) | Flutter | **CANDIDATE** |
| [GLF-CAN-085](../BLOCK_REGISTRY.md) | fl_chart | **CANDIDATE** |
| [GLF-CAN-114](../BLOCK_REGISTRY.md) | Paparazzi | **CANDIDATE** |
| [GLF-CAN-116](../BLOCK_REGISTRY.md) | Storybook | **CANDIDATE** |
| [GLF-CAN-117](../BLOCK_REGISTRY.md) | i18next + react-i18next | **CANDIDATE** |
| [GLF-CAN-118](../BLOCK_REGISTRY.md) | react-hook-form | **CANDIDATE** |
| [GLF-CAN-119](../BLOCK_REGISTRY.md) | clsx | **CANDIDATE** |
| [GLF-CAN-120](../BLOCK_REGISTRY.md) | tauri-plugin-notification + tauri-plugin-autostart | **CANDIDATE** |
| [GLF-CAN-121](../BLOCK_REGISTRY.md) | AndroidX DataStore | **CANDIDATE** |

## Ownership and boundaries

Accepted ADRs control the selected Android and Desktop foundations. Alternative UI frameworks and plugins remain candidates; do not reopen accepted Compose/Tauri baseline or add UI dependencies.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- Style Dictionary, Inter, JetBrains Mono and Lucide are owner-selected families; exact package/font artifacts and licenses remain unverified. GLF-CAN-130–137 remain CANDIDATE catalogue rows while their selected contracts are separately registered as GLF-BLK-069–076. No implementation is authorized.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
