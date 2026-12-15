# WS-01 — AI Core: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 01 — AI Core
- **Package range:** 01.01–01.13
- **Scope:** Планирование, декомпозиция, агентные абстракции, контекст, решения и Core API.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); current statuses are preserved.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR index:** [ADR-0001](../../architecture/adr/README.md), [ADR-0010](../../architecture/adr/README.md), [ADR-0011](../../architecture/adr/README.md), [ADR-0012](../../architecture/adr/README.md), [ADR-0015](../../architecture/adr/README.md), [ADR-0029–0033](../../architecture/adr/README.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-001](../BLOCK_REGISTRY.md) | Python runtime | **REGISTERED** | 0010, 0011, 0001 |
| [GLF-BLK-002](../BLOCK_REGISTRY.md) | FastAPI | **REGISTERED** | 0010, 0011, 0001 |
| [GLF-BLK-052](../BLOCK_REGISTRY.md) | openapi-typescript | **REGISTERED** | 0029 |
| [GLF-BLK-053](../BLOCK_REGISTRY.md) | Fabrikt | **REGISTERED** | 0030 |
| [GLF-BLK-054](../BLOCK_REGISTRY.md) | pydantic-settings | **REGISTERED** | 0031 |
| [GLF-BLK-055](../BLOCK_REGISTRY.md) | uuid-utils | **REGISTERED** | 0032 |
| [GLF-BLK-056](../BLOCK_REGISTRY.md) | filelock | **REGISTERED** | 0033 |

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned in the current block table; this does not mean every WBS leaf is implemented.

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
| [GLF-CAN-123](../BLOCK_REGISTRY.md) | filelock | **CANDIDATE — selected family; exact artifact evidence pending** |
| [GLF-CAN-138](../BLOCK_REGISTRY.md) | openapi-typescript | **CANDIDATE — selected family; exact artifact evidence pending** |
| [GLF-CAN-139](../BLOCK_REGISTRY.md) | Fabrikt | **CANDIDATE — selected family; exact artifact evidence pending** |
| [GLF-CAN-147](../BLOCK_REGISTRY.md) | pydantic-settings | **CANDIDATE — selected family; exact artifact evidence pending** |

## Ownership and boundaries

WS01 owns planning and decomposition only. Durable task/attempt state belongs to WS04; identity and authorization remain with WS06. Model/agent output is never authorization.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- Owner selections are recorded in ADR-0029–0033. Candidate catalogue rows remain CANDIDATE while exact artifact/version, provenance and license evidence is pending.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Unknown versions, revisions, licenses and compatibility remain unknown as in the canonical registry.
