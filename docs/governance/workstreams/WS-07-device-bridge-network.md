# WS-07 — Device Bridge & Network: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 07 — Device Bridge & Network
- **Package range:** 07.01–07.15
- **Scope:** Device pairing, authenticated transport, sync cursors/delivery, reconnect, network and remote-control consent.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0002](../../architecture/adr/README.md), [ADR-0010](../../architecture/adr/README.md), [ADR-0012](../../architecture/adr/README.md), [ADR-0013](../../architecture/adr/README.md), [ADR-0020](../../architecture/adr/README.md), [ADR-0026](../../architecture/adr/README.md), [GLF-BLK-020-tls-pinning](../../architecture/adr/drafts/GLF-BLK-020-tls-pinning.md), [ADR-0038–0039](../../architecture/adr/README.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-022](../BLOCK_REGISTRY.md) | Android durable operation outbox | **REGISTERED** | 0012, 0015, 0002 |
| [GLF-BLK-023](../BLOCK_REGISTRY.md) | Bridge/API transport boundary | **REGISTERED** | 0010, 0012, 0013, 0002 |
| [GLF-BLK-033](../BLOCK_REGISTRY.md) | Chat Bridge contract / JSON Schema | **REGISTERED** | 0020, 0026 |
| [GLF-BLK-020](../BLOCK_REGISTRY.md) | TLS pinning — OkHttp CertificatePinner for Android | **REGISTERED** | GLF-BLK-020 Proposed draft; owner selection 2026-12-15 |
| [GLF-BLK-061](../BLOCK_REGISTRY.md) | QR enrollment presentation — qrcode / qrcode.react | **REGISTERED** | 0038 |
| [GLF-BLK-062](../BLOCK_REGISTRY.md) | Kotlin Bridge date/time — kotlinx-datetime | **REGISTERED** | 0039 |

## No additional NEEDS_ADR blocks

GLF-BLK-020 is REGISTERED by owner selection of OkHttp CertificatePinner (GLF-CAN-097). Intermediate-certificate validation, backup pin, bounded rotation and a fail-closed kill switch remain validation requirements.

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
| [GLF-CAN-145](../BLOCK_REGISTRY.md) | Python qrcode / qrcode.react | **CANDIDATE — selected presentation capability; exact artifacts pending** |
| [GLF-CAN-146](../BLOCK_REGISTRY.md) | kotlinx-datetime | **CANDIDATE — selected family; exact artifact evidence pending** |

## Ownership and boundaries

Bridge transports operations; it is not identity, permission or domain authority. WS03 owns memory semantics; WS08 owns backup/restore. Sync is not backup. GLF-BLK-020 selects OkHttp CertificatePinner for Android; intermediate certificate, backup pin and fail-closed kill switch remain mandatory.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- QR presentation libraries and kotlinx-datetime are owner-selected in ADR-0038–0039; the candidate rows remain CANDIDATE until exact artifact, release, provenance and license evidence is confirmed.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
