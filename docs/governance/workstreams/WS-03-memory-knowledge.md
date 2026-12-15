# WS-03 — Memory & Knowledge: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 03 — Memory & Knowledge
- **Package range:** 03.01–03.11
- **Scope:** Семантика памяти/знаний, provenance, ingestion, indexing, retrieval, graph and deletion.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0010](../../architecture/adr/0010-*.md), [ADR-0028](../../architecture/adr/0028-*.md), [GLF-BLK-046-vector-rag-need-assessment](../../architecture/adr/drafts/GLF-BLK-046-vector-rag-need-assessment.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-034](../BLOCK_REGISTRY.md) | Owner-managed memory data model | **REGISTERED** | 0028, 0010 |

## Open requirements — NEEDS_ADR

| Block | Requirement | Status | ADR / boundary |
|---|---|---|---|
| [GLF-BLK-046](../BLOCK_REGISTRY.md) | Vector search / RAG requirement | **NEEDS_ADR** | Draft ADR-046; no engine selected |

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
| [GLF-CAN-094](../BLOCK_REGISTRY.md) | SQLite FTS5 | **CANDIDATE** |
| [GLF-CAN-100](../BLOCK_REGISTRY.md) | MarkItDown | **CANDIDATE** |
| [GLF-CAN-102](../BLOCK_REGISTRY.md) | fastembed | **CANDIDATE** |
| [GLF-CAN-104](../BLOCK_REGISTRY.md) | RapidOCR | **CANDIDATE** |
| [GLF-CAN-129](../BLOCK_REGISTRY.md) | Mnemosyne (mnemosyne-rag) | **CANDIDATE** |

## Ownership and boundaries

WS03 owns memory meaning, provenance, retrieval, retention and deletion semantics. WS07 owns transport/cursors/conflict delivery; WS08 owns backup manifests, integrity and restore. No automatic memory extraction or RAG engine selection.

## Change-control rules

- Candidate status remains **CANDIDATE** until a controlling ADR explicitly selects the capability; no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until the corresponding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means selected by an accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

