# WS-04 — Workflow & Task Management: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 04 — Workflow & Task Management
- **Package range:** 04.01–04.07
- **Scope:** Durable tasks, workflow execution, automation, retries, recovery, cancellation and supervision.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this sheet preserves its current statuses and does not independently promote candidates.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR/evidence:** [ADR-0012](../../architecture/adr/0012-*.md), [ADR-0015](../../architecture/adr/0015-*.md), [ADR-0007](../../architecture/adr/0007-*.md)

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-021](../BLOCK_REGISTRY.md) | Durable Operation Log / LocalTaskQueue semantics | **REGISTERED** | 0012, 0015, 0007 |

## Open requirements — NEEDS_ADR

No additional NEEDS_ADR block is assigned to this workstream in the current block table. This is not a claim that every WBS leaf is implemented.

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-017](../BLOCK_REGISTRY.md) | Temporal | **CANDIDATE** |
| [GLF-CAN-018](../BLOCK_REGISTRY.md) | n8n | **CANDIDATE** |
| [GLF-CAN-019](../BLOCK_REGISTRY.md) | Node-RED | **CANDIDATE** |
| [GLF-CAN-020](../BLOCK_REGISTRY.md) | NATS | **CANDIDATE** |
| [GLF-CAN-021](../BLOCK_REGISTRY.md) | RabbitMQ | **CANDIDATE** |
| [GLF-CAN-076](../BLOCK_REGISTRY.md) | Tenacity | **CANDIDATE** |

## Ownership and boundaries

WS04 is the sole durable task/attempt lifecycle owner. WS01 may plan/decompose but does not own durable execution state; WS14 remains frozen and is not reopened by this registry.

## Change-control rules

- Candidate status remains **CANDIDATE** until a controlling ADR explicitly selects the capability; no status is changed by this registry PR.
- **NEEDS_ADR** remains unresolved until the corresponding ADR is accepted; a draft or merged documentation PR alone does not promote it.
- **REGISTERED** means selected by an accepted ADR; it does not mean installed, integrated, tested end-to-end, or production-ready.
- No provider, framework, runtime, backup engine, storage destination, cryptographic library or external service is selected by this sheet.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Versions, revisions, licenses and compatibility remain as recorded in the canonical registry; unknown evidence remains unknown.

