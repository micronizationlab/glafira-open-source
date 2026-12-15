# WS-07 — Device Bridge & Network: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 07 — Device Bridge & Network
- **Package range:** 07.01–07.13
- **Scope:** Device pairing, authenticated transport, sync cursors/delivery, reconnect, network and remote-control consent.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0002](../../architecture/adr/README.md), [ADR-0010](../../architecture/adr/README.md), [ADR-0012](../../architecture/adr/README.md), [ADR-0013](../../architecture/adr/README.md), [ADR-0020](../../architecture/adr/README.md), [ADR-0026](../../architecture/adr/README.md), [GLF-BLK-020-tls-pinning](../../architecture/adr/drafts/GLF-BLK-020-tls-pinning.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-022](../BLOCK_REGISTRY.md) | Android durable operation outbox | **REGISTERED** | 0012, 0015, 0002 |
| [GLF-BLK-023](../BLOCK_REGISTRY.md) | Bridge/API transport boundary | **REGISTERED** | 0010, 0012, 0013, 0002 |
| [GLF-BLK-033](../BLOCK_REGISTRY.md) | Chat Bridge contract / JSON Schema | **REGISTERED** | 0020, 0026 |

## Open requirements — NEEDS_ADR

| Block | Requirement | Status | ADR / boundary |
|---|---|---|---|
| [GLF-BLK-020](../BLOCK_REGISTRY.md) | TLS + pairing-time certificate/key pinning | **NEEDS_ADR** | [Unnumbered GLF-BLK-020 TLS pinning working draft](../../architecture/adr/drafts/GLF-BLK-020-tls-pinning.md); governing accepted requirements: ADR-0013 and ADR-0002; concrete implementation not selected |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-033](../BLOCK_REGISTRY.md) | SyncForge | **CANDIDATE** |
| [GLF-CAN-034](../BLOCK_REGISTRY.md) | Syncular | **CANDIDATE** |
| [GLF-CAN-035](../BLOCK_REGISTRY.md) | offline-sync-sdk | **CANDIDATE** |
| [GLF-CAN-036](../BLOCK_REGISTRY.md) | Syncthing | **CANDIDATE** |
| [GLF-CAN-037](../BLOCK_REGISTRY.md) | libp2p | **CANDIDATE** |
| [GLF-CAN-038](../BLOCK_REGISTRY.md) | WebRTC | **CANDIDATE** |
| [GLF-CAN-039](../BLOCK_REGISTRY.md) | Headscale | **CANDIDATE** |
| [GLF-CAN-040](../BLOCK_REGISTRY.md) | Matrix Synapse | **CANDIDATE** |
| [GLF-CAN-097](../BLOCK_REGISTRY.md) | OkHttp CertificatePinner | **CANDIDATE** |
| [GLF-CAN-126](../BLOCK_REGISTRY.md) | hpke-http | **CANDIDATE** |

## Ownership and boundaries

Bridge transports operations; it is not identity, permission or domain authority. WS03 owns memory semantics; WS08 owns backup/restore. Sync is not backup. The TLS/pinning requirement GLF-BLK-020 is tracked in an unnumbered working draft; its controlling accepted requirements are ADR-0013 and ADR-0002. ADR-0020 is a separate accepted chat authority/consent decision, not the TLS pinning decision.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.nding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.n accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
