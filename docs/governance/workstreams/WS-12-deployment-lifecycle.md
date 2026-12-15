# WS-12 — Deployment & Lifecycle: registry and traceability

- **Workstream:** 12 — Deployment & Lifecycle
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); this map preserves canonical statuses and does not independently promote candidates.
- **Scope:** Signed updater/release packaging, process supervision, deployment profile, lifecycle operations, recovery and release integrity.
- **Relevant ADR/evidence:** [ADR-0023](../../architecture/adr/README.md), [ADR-0024](../../architecture/adr/README.md), [GLF-BLK-043 deployment profile](../../architecture/adr/drafts/GLF-BLK-043-server-deployment-host-profile.md).

## Registered blocks

| Block | Capability | Status | Controlling ADR / evidence |
|---|---|---|---|
| [GLF-BLK-030](../BLOCK_REGISTRY.md) | Tauri updater signing and verification | **REGISTERED** | ADR-0024 |
| [GLF-BLK-031](../BLOCK_REGISTRY.md) | Signed Core Lite release-candidate packaging | **REGISTERED** | ADR-0024 |
| [GLF-BLK-037](../BLOCK_REGISTRY.md) | CoreSupervisor lifecycle for the Core Lite dev/test harness | **REGISTERED** | ADR-0023 |

## Open requirements — NEEDS_ADR

| Block | Requirement | Status | Decision / evidence |
|---|---|---|---|
| [GLF-BLK-043](../BLOCK_REGISTRY.md) | Project-wide server deployment profile | **NEEDS_ADR** | Deployment topology, host/runtime profile, exact pins, secrets/TLS, health/readiness, resource limits, upgrade/rollback and restore evidence remain undecided. |

## Status summary

- **REGISTERED:** 3 — GLF-BLK-030, GLF-BLK-031, GLF-BLK-037.
- **CANDIDATE:** 0 allocated to WS-12.
- **NEEDS_ADR:** 1 — GLF-BLK-043.
- **GAP:** 0 separately enumerated WS-12 gaps.
- **P0/P1/P2:** not assigned.
- **GAP_CODE:** not assigned.

## Authority and lifecycle boundary

Stage 1 and Stage 2 are architecture/deployment labels, not project phases or a required delivery sequence. The server-hosted Mother Core is the sole authority for shared data, identity, permissions and accepted operations. Windows Core Lite is a development/test harness only. WS-12 release signing, packaging and supervision do not turn Core Lite into product authority or authorize a production release.

GLF-BLK-030 is owned and counted by WS-12. WS-09 may cross-reference it as a Desktop-client dependency, but must exclude that reference from WS-09 REGISTERED counts. No candidate is selected by appearing in this map. No code, dependency, deployment or release action is authorized by this document.

## Status semantics

- **CANDIDATE** remains CANDIDATE until the owner selects the capability in a merged controlling ADR; exact artifact/version, provenance and license gates remain separate.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be Proposed or Accepted. It does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
