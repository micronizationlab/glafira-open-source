# WS-04 — Workflow & Task Management: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 04 — Workflow & Task Management
- **Package range:** 04.01–04.09
- **Scope:** Durable tasks, workflow execution, automation, retries, recovery, cancellation and supervision.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0012](../../architecture/adr/README.md), [ADR-0015](../../architecture/adr/README.md), [ADR-0007](../../architecture/adr/README.md), [ADR-0034–0035](../../architecture/adr/README.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-021](../BLOCK_REGISTRY.md) | Durable Operation Log / LocalTaskQueue semantics | **REGISTERED** | 0012, 0015, 0007 |
| [GLF-BLK-057](../BLOCK_REGISTRY.md) | taskito workflow task scheduling | **REGISTERED** | 0034 |
| [GLF-BLK-058](../BLOCK_REGISTRY.md) | Tenacity bounded transient retries | **REGISTERED** | 0035 |

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned to this workstream in the current block table. This is not a claim that every WBS leaf is implemented.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-132](../BLOCK_REGISTRY.md) | Operation Lifecycle Presentation Adapter | **CANDIDATE — cross-workstream reference; canonical count under WS-09** |
| [GLF-CAN-136](../BLOCK_REGISTRY.md) | Error & Recovery Presentation Contract | **CANDIDATE — cross-workstream reference; canonical count under WS-09** |
| [GLF-CAN-017](../BLOCK_REGISTRY.md) | Temporal | **CANDIDATE** |
| [GLF-CAN-018](../BLOCK_REGISTRY.md) | n8n | **CANDIDATE** |
| [GLF-CAN-019](../BLOCK_REGISTRY.md) | Node-RED | **CANDIDATE** |
| [GLF-CAN-020](../BLOCK_REGISTRY.md) | NATS | **CANDIDATE** |
| [GLF-CAN-021](../BLOCK_REGISTRY.md) | RabbitMQ | **CANDIDATE** |
| [GLF-CAN-076](../BLOCK_REGISTRY.md) | Tenacity | **CANDIDATE — selected family; exact artifact evidence pending** |
| [GLF-CAN-140](../BLOCK_REGISTRY.md) | taskito | **CANDIDATE — selected family; upstream/artifact evidence pending** |
| [GLF-CAN-141](../BLOCK_REGISTRY.md) | pulse-queue | **CANDIDATE — unselected** |

## Ownership and boundaries

WS04 is the sole durable task/attempt lifecycle owner. WS01 may plan/decompose but does not own durable execution state; WS14 remains frozen and is not reopened by this registry.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- taskito and Tenacity are owner-selected in ADR-0034–0035; candidate rows remain CANDIDATE until exact artifact, provenance and license evidence is confirmed.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.
