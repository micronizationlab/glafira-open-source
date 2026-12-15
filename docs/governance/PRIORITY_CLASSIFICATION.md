# Priority classification — owner decision, 2026-12-15

> This document records the owner's P0/P1/P2 execution priority classification separately from component selection and registry lifecycle. Priority is not a component status, ADR acceptance, implementation authorization, GAP_CODE, or production-readiness assessment.

## Rules

- REGISTERED / CANDIDATE / NEEDS_ADR describe architecture-selection lifecycle only.
- P0 / P1 / P2 describe execution priority only. A CANDIDATE may be prioritized for evaluation without being selected; a REGISTERED block may be prioritized without being implemented.
- This classification does not authorize code, dependency, manifest, lockfile, workflow, RRS or Voice changes.
- Owner-selected providers remain fixed. Unselected candidates remain CANDIDATE.
- No GAP_CODE is assigned.

## P0 — critical security and recovery controls

| Work item | Fixed decision / boundary | Priority |
|---|---|---|
| Ed25519 device signing | Bouncy Castle selected for Android API 26–32; direct instance, explicit software-key custody; no global provider replacement | P0 |
| TLS certificate pinning | OkHttp CertificatePinner selected; platform TLS validation, backup pin, bounded rotation and fail-closed behavior remain evidence requirements | P0 |
| Backup restore | restic selected; isolated restore, key recovery, integrity/tamper checks and database-consistent snapshots remain mandatory | P0 |
| Migration journal | Preserve stable operation identity, idempotency, durable ACKs, tombstones, checkpoints and reconciliation; no migration framework is selected by this priority | P0 |
| MCP trust | Core-owned signed-manifest trust, permission checks, owner consent and sandbox boundaries; MCP SDK is not authority | P0 |
| Observability redaction | Redaction before serialization, deny-by-default fields, retention/TTL, local-first diagnostics and explicit export consent | P0 |

## P1 — foundational architecture and supply-chain controls

| Work item | Fixed decision / boundary | Priority |
|---|---|---|
| FTS5 retrieval baseline | SQLite FTS5 selected; vector DBs CAN-009–016 remain unselected | P1 |
| HPKE proof of concept | pyhpke selected for the RFC 9180 suite; rfc9180-py and hpke-http are not selected | P1 |
| Server deployment profile | Podman selected by owner; deployment evidence and operational gates remain open | P1 |
| Supply-chain assurance | Dependency provenance, exact versions, licenses/notices, SBOM and reproducible verification | P1 |

## P2 — deferred expansion

| Work item | Boundary | Priority |
|---|---|---|
| Voice | Unselected / frozen; priority does not authorize work | P2 |
| OSINT / workforce | Unselected; no scope or provider selection | P2 |
| Token / B2B | Unselected; no scope or provider selection | P2 |
| Design-system expansion | Existing selected foundations remain fixed; further expansion and implementation evidence are deferred | P2 |

## Explicitly unselected candidates

The following remain CANDIDATE and are not promoted by this priority document: vector DB (GLF-CAN-009–016), Huey, pulse-queue, rfc9180-py, hpke-http, yoyo-migrations, Tabler, Phosphor, Prometheus, Grafana, Loki, Timber, MarkItDown and RapidOCR. Voice, OSINT/workforce and token/B2B remain unselected.

## Governance

This is a documentation-only classification. It does not alter any block's REGISTERED/CANDIDATE status, ADR lifecycle, provider choice, workstream ownership or authorization boundary. No implementation, dependency, code, workflow, RRS or Voice changes. No production-readiness claim.
