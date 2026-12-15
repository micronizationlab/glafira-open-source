# WS-06 — Identity & Security: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 06 — Identity & Security
- **Package range:** 06.01–06.17
- **Scope:** Owner/device identity, sessions, authorization, data protection, key lifecycle, execution security and incident response.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0013](../../architecture/adr/0013-*.md), [ADR-0016](../../architecture/adr/0016-*.md), [ADR-0020](../../architecture/adr/0020-*.md), [ADR-0026](../../architecture/adr/0026-*.md), [GLF-BLK-032-chat-e2ee](../../architecture/adr/drafts/GLF-BLK-032-chat-e2ee.md), [GLF-BLK-041-identity-authority-enrollment-recovery](../../architecture/adr/drafts/GLF-BLK-041-identity-authority-enrollment-recovery.md), [GLF-BLK-048-android-ed25519](../../architecture/adr/drafts/GLF-BLK-048-android-ed25519.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-015](../BLOCK_REGISTRY.md) | Argon2id / argon2-cffi | **REGISTERED** | 0016 |
| [GLF-BLK-016](../BLOCK_REGISTRY.md) | cryptography (Python) | **REGISTERED** | 0016 |
| [GLF-BLK-017](../BLOCK_REGISTRY.md) | Ed25519 device identity | **REGISTERED** | 0013, 0016, 0020 |
| [GLF-BLK-018](../BLOCK_REGISTRY.md) | Android Keystore | **REGISTERED** | 0013, 0020, 0002 |
| [GLF-BLK-019](../BLOCK_REGISTRY.md) | Windows DPAPI / Credential Manager | **REGISTERED** | 0013 |
| [GLF-BLK-038](../BLOCK_REGISTRY.md) | Tauri owner command guard + auth serialization + active-generation guard | **REGISTERED** | 0023, repository |

## Open requirements — NEEDS_ADR

| Block | Requirement | Status | ADR / boundary |
|---|---|---|---|
| [GLF-BLK-032](../BLOCK_REGISTRY.md) | Chat E2EE algorithm suite | **NEEDS_ADR** | Draft ADR-032; audited implementation/provider not selected |
| [GLF-BLK-041](../BLOCK_REGISTRY.md) | Central Mother identity requirement and provider boundary | **NEEDS_ADR** | Draft ADR-041; provider not selected |
| [GLF-BLK-048](../BLOCK_REGISTRY.md) | Android Ed25519 API compatibility requirement | **NEEDS_ADR** | Draft ADR-048; compatibility/provider not selected |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-026](../BLOCK_REGISTRY.md) | Keycloak | **CANDIDATE** |
| [GLF-CAN-027](../BLOCK_REGISTRY.md) | Authentik | **CANDIDATE** |
| [GLF-CAN-028](../BLOCK_REGISTRY.md) | OpenBao | **CANDIDATE** |
| [GLF-CAN-029](../BLOCK_REGISTRY.md) | OPA | **CANDIDATE** |
| [GLF-CAN-030](../BLOCK_REGISTRY.md) | Casbin | **CANDIDATE** |
| [GLF-CAN-031](../BLOCK_REGISTRY.md) | age | **CANDIDATE** |
| [GLF-CAN-032](../BLOCK_REGISTRY.md) | libsodium | **CANDIDATE** |
| [GLF-CAN-073](../BLOCK_REGISTRY.md) | Tink Java / Android | **CANDIDATE** |
| [GLF-CAN-081](../BLOCK_REGISTRY.md) | Native platform credential vault APIs | **CANDIDATE** |
| [GLF-CAN-098](../BLOCK_REGISTRY.md) | pyhpke | **CANDIDATE** |
| [GLF-CAN-125](../BLOCK_REGISTRY.md) | rfc9180-py | **CANDIDATE** |

## Ownership and boundaries

Identity authority remains GLAFIRA-owned. Candidate IdPs and crypto libraries remain CANDIDATE; external IdP authority, federation, provider and cryptographic implementation are not selected here.

## Change-control rules

- Candidate status remains **CANDIDATE** until a controlling ADR explicitly selects the capability; no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until the corresponding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means selected by an accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

