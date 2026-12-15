# WS-06 — Identity & Security: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 06 — Identity & Security
- **Package range:** 06.01–06.19
- **Scope:** Owner/device identity, sessions, authorization, data protection, key lifecycle, execution security and incident response.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0013](../../architecture/adr/README.md), [ADR-0016](../../architecture/adr/README.md), [ADR-0020](../../architecture/adr/README.md), [ADR-0026](../../architecture/adr/README.md), [ADR-0036–0037](../../architecture/adr/README.md), [ADR-049](../../architecture/adr/drafts/GLF-BLK-049-identity-provider-selection.md), [GLF-BLK-032-chat-e2ee](../../architecture/adr/drafts/GLF-BLK-032-chat-e2ee.md), [GLF-BLK-041-identity-authority-enrollment-recovery](../../architecture/adr/drafts/GLF-BLK-041-identity-authority-enrollment-recovery.md), [GLF-BLK-048-android-ed25519](../../architecture/adr/drafts/GLF-BLK-048-android-ed25519.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-015](../BLOCK_REGISTRY.md) | Argon2id / argon2-cffi | **REGISTERED** | 0016 |
| [GLF-BLK-016](../BLOCK_REGISTRY.md) | cryptography (Python) | **REGISTERED** | 0016 |
| [GLF-BLK-017](../BLOCK_REGISTRY.md) | Ed25519 device identity | **REGISTERED** | 0013, 0016, 0020 |
| [GLF-BLK-018](../BLOCK_REGISTRY.md) | Android Keystore | **REGISTERED** | 0013, 0020, 0002 |
| [GLF-BLK-019](../BLOCK_REGISTRY.md) | Windows DPAPI / Credential Manager | **REGISTERED** | 0013 |
| [GLF-BLK-038](../BLOCK_REGISTRY.md) | Tauri owner command guard + auth serialization + active-generation guard | **REGISTERED** | 0023, repository |
| [GLF-BLK-041](../BLOCK_REGISTRY.md) | Core-owned central Mother identity authority | **REGISTERED** | ADR-049 (owner-selected); lifecycle/security evidence gates remain |
| [GLF-BLK-048](../BLOCK_REGISTRY.md) | Android Ed25519 API 26–32 — Bouncy Castle, software custody | **REGISTERED** | GLF-BLK-048 Proposed ADR; owner selection 2026-12-15 |
| [GLF-BLK-032](../BLOCK_REGISTRY.md) | Chat E2EE HPKE — pyhpke selected for Python POC | **REGISTERED — POC scope; crypto suitability gates remain** | GLF-BLK-032 owner-selection addendum; ADR-0020/0026 |
| [GLF-BLK-059](../BLOCK_REGISTRY.md) | Python keyring OS credential-store adapter | **REGISTERED** | 0036 |
| [GLF-BLK-060](../BLOCK_REGISTRY.md) | Tauri secure-store adapter | **REGISTERED** | 0037 |

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned to this workstream in the current block table. The Python HPKE POC selection does not establish a production cryptographic suite or Android interoperability.


## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-133](../BLOCK_REGISTRY.md) | Approval-to-Core Binding Contract | **CANDIDATE — cross-workstream reference; canonical count under WS-09** |
| [GLF-CAN-026](../BLOCK_REGISTRY.md) | Keycloak | **CANDIDATE** |
| [GLF-CAN-027](../BLOCK_REGISTRY.md) | Authentik | **CANDIDATE** |
| [GLF-CAN-028](../BLOCK_REGISTRY.md) | OpenBao | **CANDIDATE** |
| [GLF-CAN-029](../BLOCK_REGISTRY.md) | OPA | **CANDIDATE** |
| [GLF-CAN-030](../BLOCK_REGISTRY.md) | Casbin | **CANDIDATE** |
| [GLF-CAN-031](../BLOCK_REGISTRY.md) | age | **CANDIDATE** |
| [GLF-CAN-032](../BLOCK_REGISTRY.md) | libsodium | **CANDIDATE** |
| [GLF-CAN-073](../BLOCK_REGISTRY.md) | Tink Java / Android | **CANDIDATE** |
| [GLF-CAN-081](../BLOCK_REGISTRY.md) | Native platform credential vault APIs | **CANDIDATE** |
| [GLF-CAN-098](../BLOCK_REGISTRY.md) | pyhpke | **CANDIDATE — selected for Python POC; exact artifact evidence pending** |
| [GLF-CAN-142](../BLOCK_REGISTRY.md) | Python keyring | **CANDIDATE — selected family; exact artifact/backend evidence pending** |
| [GLF-CAN-143](../BLOCK_REGISTRY.md) | tauri-plugin-secure-store | **CANDIDATE — selected family; upstream/artifact evidence pending** |
| [GLF-CAN-099](../BLOCK_REGISTRY.md) | Bouncy Castle (bcprov) | **CANDIDATE — selected family; exact artifact/version pending** |
| [GLF-CAN-125](../BLOCK_REGISTRY.md) | rfc9180-py | **CANDIDATE** |

## Ownership and boundaries

Identity authority is Core-owned by explicit owner selection in ADR-049. Keycloak and Authentik are rejected and remain only as historical catalogue entries; no external IdP or federation provider is selected. The owner selected pyhpke for a scoped Python HPKE POC; this does not establish production crypto suitability or Android interoperability. Python keyring and tauri-plugin-secure-store are selected storage adapters only; Core-owned authority remains unchanged.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- Core-owned identity is selected by ADR-049; no external IdP, federation provider or cryptographic library is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
