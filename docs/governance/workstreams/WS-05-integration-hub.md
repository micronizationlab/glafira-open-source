# WS-05 — Integration Hub: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 05 — Integration Hub
- **Package range:** 05.01–05.05
- **Scope:** Versioned API/protocol adapters, MCP/tool lifecycle, plugin manifests and external service connectors.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0012](../../architecture/adr/README.md), [ADR-0026](../../architecture/adr/README.md), [GLF-BLK-044-mcp-plugin-manifest-trust-sandbox](../../architecture/adr/drafts/GLF-BLK-044-mcp-plugin-manifest-trust-sandbox.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-044](../BLOCK_REGISTRY.md) | MCP Python SDK with Core-owned trust and sandbox boundary | **REGISTERED** | GLF-BLK-044 Proposed ADR; owner selection 2026-12-15 |

## No additional NEEDS_ADR blocks

GLF-BLK-044 is REGISTERED by owner selection of MCP Python SDK; Core-owned trust, authorization, manifest validation and sandbox requirements remain mandatory evidence/implementation gates.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-022](../BLOCK_REGISTRY.md) | MCP Python SDK | **CANDIDATE — selected family; exact release pending** |
| [GLF-CAN-023](../BLOCK_REGISTRY.md) | FastMCP | **CANDIDATE — not selected** |
| [GLF-CAN-024](../BLOCK_REGISTRY.md) | Apache APISIX | **CANDIDATE** |
| [GLF-CAN-025](../BLOCK_REGISTRY.md) | Envoy | **CANDIDATE** |
| [GLF-CAN-082](../BLOCK_REGISTRY.md) | Dify | **CANDIDATE** |

## Ownership and boundaries

MCP Python SDK (GLF-CAN-022) is owner-selected; FastMCP (GLF-CAN-023) is not selected. MCP transport does not grant Core authority. Core-owned authorization, signed-manifest trust, install/update permissions, isolation and lifecycle remain mandatory. Exact SDK release/license remain unpinned.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
