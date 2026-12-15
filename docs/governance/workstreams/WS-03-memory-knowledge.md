# WS-03 — Memory & Knowledge: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 03 — Memory & Knowledge
- **Package range:** 03.01–03.11
- **Scope:** Семантика памяти/знаний, provenance, ingestion, indexing, retrieval, graph and deletion.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); current statuses are preserved.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR index:** [ADR-0010](../../architecture/adr/README.md), [ADR-0028](../../architecture/adr/README.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-034](../BLOCK_REGISTRY.md) | Owner-managed memory data model | **REGISTERED** | 0028, 0010 |
| [GLF-BLK-046](../BLOCK_REGISTRY.md) | SQLite FTS5 retrieval baseline; vector DB deferred pending need-evidence | **REGISTERED** | GLF-BLK-046 Proposed ADR; owner selection 2026-12-15 |

## Retrieval boundary

SQLite FTS5 (GLF-CAN-094) is the owner-selected lexical baseline. Need-evidence must be gathered on owner-approved tasks before any vector DB is considered. No vector DB or automatic memory extraction is selected.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-009](../BLOCK_REGISTRY.md) | sqlite-vec | **CANDIDATE** |
| [GLF-CAN-010](../BLOCK_REGISTRY.md) | LanceDB | **CANDIDATE** |
| [GLF-CAN-011](../BLOCK_REGISTRY.md) | Mem0 | **CANDIDATE** |
| [GLF-CAN-012](../BLOCK_REGISTRY.md) | Qdrant | **CANDIDATE** |
| [GLF-CAN-013](../BLOCK_REGISTRY.md) | Milvus | **CANDIDATE** |
| [GLF-CAN-014](../BLOCK_REGISTRY.md) | pgvector | **CANDIDATE** |
| [GLF-CAN-015](../BLOCK_REGISTRY.md) | LlamaIndex | **CANDIDATE** |
| [GLF-CAN-016](../BLOCK_REGISTRY.md) | RAGFlow | **CANDIDATE** |
| [GLF-CAN-094](../BLOCK_REGISTRY.md) | SQLite FTS5 | **CANDIDATE — selected baseline family; exact build evidence pending** |
| [GLF-CAN-100](../BLOCK_REGISTRY.md) | MarkItDown | **CANDIDATE** |
| [GLF-CAN-102](../BLOCK_REGISTRY.md) | fastembed | **CANDIDATE** |
| [GLF-CAN-104](../BLOCK_REGISTRY.md) | RapidOCR | **CANDIDATE** |
| [GLF-CAN-129](../BLOCK_REGISTRY.md) | Mnemosyne (mnemosyne-rag) | **CANDIDATE** |

## Ownership and boundaries

WS03 owns memory meaning, provenance, retrieval, retention and deletion semantics. WS07 owns transport/cursors/conflict delivery; WS08 owns backup manifests, integrity and restore.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- No provider, framework, runtime, storage destination or library is selected here.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Unknown versions, revisions, licenses and compatibility remain unknown as in the canonical registry.
