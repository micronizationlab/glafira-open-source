# WS-02 — AI Engines: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 02 — AI Engines
- **Package range:** 02.01–02.12
- **Scope:** Модельные runtime, адаптеры, маршрутизация, совместимость запросов и compute.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0001](../../architecture/adr/0001-*.md), [ADR-0014](../../architecture/adr/0014-*.md), [ADR-0015](../../architecture/adr/0015-*.md), [ADR-0023](../../architecture/adr/0023-*.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-024](../BLOCK_REGISTRY.md) | Model Router interface | **REGISTERED** | 0014, 0015 |
| [GLF-BLK-025](../BLOCK_REGISTRY.md) | llama.cpp adapter | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-026](../BLOCK_REGISTRY.md) | Ollama server runtime | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-027](../BLOCK_REGISTRY.md) | Qwen2.5-14B-Instruct | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-028](../BLOCK_REGISTRY.md) | Qwen2.5-Coder-14B / 7B | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-029](../BLOCK_REGISTRY.md) | Qwen2.5-1.5B-Instruct-GGUF | **REGISTERED** | 0001 |
| [GLF-BLK-036](../BLOCK_REGISTRY.md) | ModelEnvironment loopback validation + environment allowlist | **REGISTERED** | 0023, repository PR #475 |
| [GLF-BLK-040](../BLOCK_REGISTRY.md) | Core Lite loopback model health probe | **REGISTERED** | 0023, repository |

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned to this workstream in the current block table. This is not a claim that every WBS leaf is implemented.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-006](../BLOCK_REGISTRY.md) | vLLM | **CANDIDATE** |
| [GLF-CAN-007](../BLOCK_REGISTRY.md) | LocalAI | **CANDIDATE** |
| [GLF-CAN-008](../BLOCK_REGISTRY.md) | LiteLLM | **CANDIDATE** |
| [GLF-CAN-079](../BLOCK_REGISTRY.md) | local-engine-router | **CANDIDATE** |

## Ownership and boundaries

Model Router is the stable abstraction. Optional runtimes/adapters remain optional; no candidate is a provider choice, and no cloud fallback or mandatory LLM is implied.

## Change-control rules

- Candidate status remains **CANDIDATE** until a controlling ADR explicitly selects the capability; no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until the corresponding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means selected by an accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

