# WS-02 — AI Engines: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 02 — AI Engines
- **Package range:** 02.01–02.12
- **Scope:** Модельные runtime, адаптеры, маршрутизация, совместимость запросов и compute.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); current statuses are preserved.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR index:** [ADR-0001](../../architecture/adr/README.md), [ADR-0014](../../architecture/adr/README.md), [ADR-0015](../../architecture/adr/README.md), [ADR-0023](../../architecture/adr/README.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-024](../BLOCK_REGISTRY.md) | Model Router interface | **REGISTERED** | 0014, 0015 |
| [GLF-BLK-025](../BLOCK_REGISTRY.md) | llama.cpp adapter | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-026](../BLOCK_REGISTRY.md) | Ollama server runtime | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-027](../BLOCK_REGISTRY.md) | Qwen2.5-14B-Instruct | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-028](../BLOCK_REGISTRY.md) | Qwen2.5-Coder-14B / 7B | **REGISTERED** | 0001, 0014 |
| [GLF-BLK-029](../BLOCK_REGISTRY.md) | Qwen2.5-1.5B-Instruct-GGUF | **REGISTERED** | 0001 |
| [GLF-BLK-036](../BLOCK_REGISTRY.md) | ModelEnvironment loopback validation + environment allowlist | **REGISTERED** | 0023, PR #475 |
| [GLF-BLK-040](../BLOCK_REGISTRY.md) | Core Lite loopback model health probe | **REGISTERED** | 0023, repository |

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned in the current block table; this does not mean every WBS leaf is implemented.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-006](../BLOCK_REGISTRY.md) | vLLM | **CANDIDATE** |
| [GLF-CAN-007](../BLOCK_REGISTRY.md) | LocalAI | **CANDIDATE** |
| [GLF-CAN-008](../BLOCK_REGISTRY.md) | LiteLLM | **CANDIDATE** |
| [GLF-CAN-079](../BLOCK_REGISTRY.md) | local-engine-router | **CANDIDATE** |

## Ownership and boundaries

Model Router is the stable abstraction. Optional runtimes/adapters remain optional; no candidate is a provider choice, no cloud fallback and no mandatory LLM are implied.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- No provider, framework, runtime, storage destination or library is selected here.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Unknown versions, revisions, licenses and compatibility remain unknown as in the canonical registry.
