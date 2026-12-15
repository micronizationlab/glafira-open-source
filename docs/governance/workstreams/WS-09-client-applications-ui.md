# WS-09 — Client Applications & UI: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 09 — Client Applications & UI
- **Package range:** 09.01–09.27
- **Scope:** Android/Desktop clients, UI foundations, design system, shared client logic, accessibility and platform UX.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0002](../../architecture/adr/0002-*.md), [ADR-0010](../../architecture/adr/0010-*.md), [ADR-0011](../../architecture/adr/0011-*.md), [ADR-0015](../../architecture/adr/0015-*.md), [ADR-0022](../../architecture/adr/0022-*.md), [ADR-0023](../../architecture/adr/0023-*.md), [ADR-0024](../../architecture/adr/0024-*.md)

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

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned to this workstream in the current block table. This is not a claim that every WBS leaf is implemented.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-045](../BLOCK_REGISTRY.md) | Tauri window-state plugin | **CANDIDATE** |
| [GLF-CAN-046](../BLOCK_REGISTRY.md) | Radix UI | **CANDIDATE** |
| [GLF-CAN-047](../BLOCK_REGISTRY.md) | shadcn/ui | **CANDIDATE** |
| [GLF-CAN-048](../BLOCK_REGISTRY.md) | Tailwind CSS | **CANDIDATE** |
| [GLF-CAN-049](../BLOCK_REGISTRY.md) | Lucide | **CANDIDATE** |
| [GLF-CAN-050](../BLOCK_REGISTRY.md) | Tabler Icons | **CANDIDATE** |
| [GLF-CAN-051](../BLOCK_REGISTRY.md) | Phosphor Icons | **CANDIDATE** |
| [GLF-CAN-052](../BLOCK_REGISTRY.md) | Style Dictionary | **CANDIDATE** |
| [GLF-CAN-053](../BLOCK_REGISTRY.md) | Inter font | **CANDIDATE** |
| [GLF-CAN-054](../BLOCK_REGISTRY.md) | JetBrains Mono | **CANDIDATE** |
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

- Candidate status remains **CANDIDATE** until a controlling ADR explicitly selects the capability; no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until the corresponding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means selected by an accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

