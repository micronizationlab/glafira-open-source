# WS-05 — Integration Hub: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 05 — Integration Hub
- **Package range:** 05.01–05.05
- **Scope:** Versioned API/protocol adapters, MCP/tool lifecycle, plugin manifests and external service connectors.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0012](../../architecture/adr/README.md), [ADR-0026](../../architecture/adr/README.md), [GLF-BLK-044-mcp-plugin-manifest-trust-sandbox](../../architecture/adr/drafts/GLF-BLK-044-mcp-plugin-manifest-trust-sandbox.md)

## Registered blocks

No ADR-selected production/implementation block is registered for this workstream in the current block table.

## Open requirements — NEEDS_ADR

| Block | Requirement | Status | ADR / boundary |
|---|---|---|---|
| [GLF-BLK-044](../BLOCK_REGISTRY.md) | MCP / plugin runtime requirement | **NEEDS_ADR** | Draft ADR-044; runtime/sandbox/trust not selected |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-022](../BLOCK_REGISTRY.md) | MCP SDK / protocol | **CANDIDATE** |
| [GLF-CAN-023](../BLOCK_REGISTRY.md) | FastMCP | **CANDIDATE** |
| [GLF-CAN-024](../BLOCK_REGISTRY.md) | Apache APISIX | **CANDIDATE** |
| [GLF-CAN-025](../BLOCK_REGISTRY.md) | Envoy | **CANDIDATE** |
| [GLF-CAN-082](../BLOCK_REGISTRY.md) | Dify | **CANDIDATE** |

## Ownership and boundaries

MCP/protocol transport does not grant Core authority. Core authorization, manifest trust, install/update permissions, isolation and lifecycle remain explicit requirements; candidates are not chosen.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.nding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.n accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
