# WS-11 — Observability & Quality: registry and traceability

> Registry-only workstream sheet. This is an index of evidence and existing decisions, not an approval, implementation claim, or production-readiness statement.

- **Workstream:** 11 — Observability & Quality
- **Package range:** 11.01–11.11
- **Scope:** Monitoring, logs, privacy-safe diagnostics, test infrastructure, performance and AI quality evaluation.
- **Canonical status source:** [Block Registry](../BLOCK_REGISTRY.md); current statuses are preserved.
- **Catalogue:** [OSS Component Candidate Catalogue](../../../OSS_COMPONENT_CATALOG.md)
- **Relevant ADR index:** [ADR index](../../architecture/adr/README.md)
- **Open decision:** [Draft ADR-045 — observability, redaction and retention](../../architecture/adr/drafts/GLF-BLK-045-observability-redaction-retention-contract.md)

## Registered blocks

No external observability stack is selected in the current block table. Existing local diagnostics, CI and test infrastructure are not evidence that an external telemetry backend has been selected or that production observability is complete.

## Open requirements — NEEDS_ADR

| Block | Requirement | Status | ADR / boundary |
|---|---|---|---|
| [GLF-BLK-045](../BLOCK_REGISTRY.md) | Project-wide observability requirement | **NEEDS_ADR** | Draft ADR-045; telemetry/logging stack, redaction, retention and export policy not selected |

## Candidate inventory — status unchanged

| Candidate | Name | Status |
|---|---|---|
| [GLF-CAN-061](../BLOCK_REGISTRY.md) | OpenTelemetry Collector | **CANDIDATE** |
| [GLF-CAN-062](../BLOCK_REGISTRY.md) | Prometheus | **CANDIDATE** |
| [GLF-CAN-063](../BLOCK_REGISTRY.md) | Grafana | **CANDIDATE** |
| [GLF-CAN-064](../BLOCK_REGISTRY.md) | Loki | **CANDIDATE** |
| [GLF-CAN-065](../BLOCK_REGISTRY.md) | k6 | **CANDIDATE** |
| [GLF-CAN-066](../BLOCK_REGISTRY.md) | Testcontainers | **CANDIDATE** |
| [GLF-CAN-075](../BLOCK_REGISTRY.md) | structlog | **CANDIDATE** |
| [GLF-CAN-078](../BLOCK_REGISTRY.md) | pytest | **CANDIDATE** |
| [GLF-CAN-089](../BLOCK_REGISTRY.md) | Kermit | **CANDIDATE** |
| [GLF-CAN-096](../BLOCK_REGISTRY.md) | OpenTelemetry SDKs (Python / Java) | **CANDIDATE** |
| [GLF-CAN-112](../BLOCK_REGISTRY.md) | Maestro | **CANDIDATE** |
| [GLF-CAN-113](../BLOCK_REGISTRY.md) | tauri-driver | **CANDIDATE** |
| [GLF-CAN-115](../BLOCK_REGISTRY.md) | LeakCanary | **CANDIDATE** |
| [GLF-CAN-128](../BLOCK_REGISTRY.md) | docfold | **CANDIDATE** |

## Ownership and boundaries

WS11 owns quality evidence, health/metrics/logging requirements and test/performance evaluation. Application domains own their business events and authorization. Telemetry collection/export must remain privacy-safe, redacted, retention-bounded and explicitly consented where data leaves the local boundary. Candidate tooling is not approved for runtime use.

## Change-control rules

- **CANDIDATE** remains CANDIDATE until the owner explicitly selects the capability in a merged controlling ADR; an exact artifact/version, provenance or license gate may remain open and must be stated separately.
- **NEEDS_ADR** remains unresolved until an owner selection is recorded in a merged controlling ADR. A draft, or a merged ADR that records no concrete owner selection, does not resolve it.
- **REGISTERED** means the owner explicitly selected the capability in a merged controlling ADR. The ADR lifecycle may be **Proposed** or **Accepted**; REGISTERED does not change that lifecycle status and does not mean installed, integrated, tested end-to-end, production-ready or authorized for implementation.
- No telemetry backend, exporter, testing framework or runtime dependency is selected here.
- No dependencies, manifests, lockfiles, code, workflows, branch protection, required checks, RRS or Voice implementation are changed.
- Unknown versions, revisions, licenses and compatibility remain unknown as in the canonical registry.
