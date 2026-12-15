# WS-10 — Voice & Multimodal: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 10 — Voice & Multimodal
- **Package range:** 10.01–10.05
- **Scope:** Registry-only inventory of the frozen Voice & Multimodal workstream; no implementation or voice specification work is included.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Scope freeze:** [Product Scope Freeze](../../architecture/PRODUCT_SCOPE_FREEZE.md).
- **Candidate source:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md).

## Registered blocks

No ADR-selected production/implementation block is registered for this workstream in the current block table.

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned to this workstream in the current block table. This is not a claim that every WBS leaf is implemented.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-059](../BLOCK_REGISTRY.md) | Whisper.cpp | **CANDIDATE** |
| [GLF-CAN-060](../BLOCK_REGISTRY.md) | sherpa-onnx | **CANDIDATE** |
| [GLF-CAN-086](../BLOCK_REGISTRY.md) | Whisper | **CANDIDATE** |
| [GLF-CAN-087](../BLOCK_REGISTRY.md) | Vosk | **CANDIDATE** |
| [GLF-CAN-088](../BLOCK_REGISTRY.md) | Piper | **CANDIDATE** |

## Ownership and boundaries

FROZEN/PARKED. This PR adds only a governance cross-reference. It does not modify 10-voice-multimodal/, Voice code, specifications, models, voice assets, dependencies or runtime behavior. Reopening requires separate scope approval and license/privacy review.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.nding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.n accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

## Frozen-scope handling

This record is intentionally limited to existing candidate IDs and the frozen status. No voice/multimodal work is opened, specified, benchmarked or authorized. No changes are made under `10-voice-multimodal/`.
