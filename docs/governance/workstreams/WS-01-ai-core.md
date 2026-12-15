# WS-01 — AI Core: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 01 — AI Core
- **Package range:** 01.01–01.08
- **Scope:** Планирование, декомпозиция, агентные абстракции, контекст, решения и Core API.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0001](../../architecture/adr/0001-*.md), [ADR-0010](../../architecture/adr/0010-*.md), [ADR-0011](../../architecture/adr/0011-*.md), [ADR-0012](../../architecture/adr/0012-*.md), [ADR-0015](../../architecture/adr/0015-*.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-001](../BLOCK_REGISTRY.md) | Python runtime | **REGISTERED** | 0010, 0011, 0001 |
| [GLF-BLK-002](../BLOCK_REGISTRY.md) | FastAPI | **REGISTERED** | 0010, 0011, 0001 |

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned to this workstream in the current block table. This is not a claim that every WBS leaf is implemented.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-001](../BLOCK_REGISTRY.md) | LangGraph | **CANDIDATE** |
| [GLF-CAN-002](../BLOCK_REGISTRY.md) | Microsoft Semantic Kernel | **CANDIDATE** |
| [GLF-CAN-003](../BLOCK_REGISTRY.md) | Agno | **CANDIDATE** |
| [GLF-CAN-004](../BLOCK_REGISTRY.md) | Haystack | **CANDIDATE** |
| [GLF-CAN-005](../BLOCK_REGISTRY.md) | Koog | **CANDIDATE** |
| [GLF-CAN-074](../BLOCK_REGISTRY.md) | Pydantic | **CANDIDATE** |
| [GLF-CAN-122](../BLOCK_REGISTRY.md) | uuid-utils UUIDv7 | **CANDIDATE** |
| [GLF-CAN-123](../BLOCK_REGISTRY.md) | filelock | **CANDIDATE** |

## Ownership and boundaries

WS01 owns planning and decomposition only. Durable task/attempt state belongs to WS04; identity and authorization remain with WS06; it must not turn model/agent output into authorization.

## Change-control rules

- Candidate status remains **CANDIDATE** until a controlling ADR explicitly selects the capability; no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until the corresponding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means selected by an accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

