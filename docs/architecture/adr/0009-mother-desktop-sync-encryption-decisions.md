> **Latest Stage 1 owner decision — 2026-12-06:** ADR-0010 through ADR-0015 are the current normative decisions for the Android + Windows integration stage. They supersede only conflicting Stage 1 statements in this historical ADR, including the server-hosted Mother topology and the prohibition on a Windows-hosted Core Lite. Stage 1 uses Windows Desktop (Tauri shell) + separate Python Core Lite + SQLite as the shared local authority, with Android as an authenticated client. Stage 2 remains the full Mother Core deployment with PostgreSQL and server model runtime. Compatible security, operation-log, idempotency, durable-ACK, tombstone, model-router and recovery requirements remain applicable. This notice does not claim implementation.


# ADR-0009 — Desktop client, synchronization, encryption and worker refinements

- **Status:** Accepted with explicit Stage 1 topology supersession
- **Date:** 2026-12-04; topology reconciliation: 2026-12-05; owner autonomy/model/recovery clarification: 2026-12-06
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Stage 1 desktop/mobile clients and server execution boundary

This ADR is incorporated as a dated normative refinement in ADR-0007. The owner-approved Stage 1 topology and P0.1 canonical ADR/topology baseline take precedence wherever the original 2026-12-04 local-sidecar design conflicts with the 2026-12-05/2026-12-06 server-hosted Mother and Android autonomy decisions. The initial server is the owner's own computer; Android retains an owner-only local credential vault and OS-authorized phone capabilities during both server-outage states; Qwen is the primary self-hosted server model; RPO/RTO targets are 24/8 hours.

The decisions below are classified so that compatible requirements remain in force without preserving an obsolete runtime topology.

## 1. Accepted desktop client foundation — retained

The desktop frontend direction remains **React + TypeScript + Vite**, with Zod for runtime schema validation, TanStack Query for server data lifecycle/cache, React Hook Form or a reviewed equivalent, routing, design tokens, accessibility baseline, and Vitest/Testing Library/Playwright/MSW for testing.

The accepted desktop shell/host remains Tauri 2 + Rust under ADR-0006. Exact dependency versions, licenses and security posture must be pinned/reviewed during implementation.

These are client technologies. They do not imply that the desktop client hosts the Mother Core.

## 2. Mother connection boundary — superseded and to be re-specified

The original decision for Mother Desktop to communicate with a locally hosted Core over loopback HTTP/SSE, including a randomized local port and per-run secret, described the former local-sidecar topology.

**That local-sidecar connection is superseded for Stage 1.** GLAFIRA Server Desktop is an authenticated client of the server-hosted Mother Core. Do not use a loopback-only endpoint as its primary Mother connection and do not implement local/server authority switching.

The exact remote API/Bridge transport, endpoint paths, authentication/session protocol, event streaming, origin validation, replay protection, rate limits and health contract must be specified in the owning API/Bridge documents. SSE or WebSocket may be selected per operation when justified by that contract; this ADR does not invent a remote protocol.

A loopback IPC channel may be used only for a separately specified local desktop OS integration (for example, a tray/status component), with least privilege and no Mother authority. Such IPC must not be mistaken for the server API.

## 3. Windows Core lifecycle — superseded for Stage 1

The original decision to supervise a Python Mother Core sidecar from Tauri, use a Windows Job Object with KILL_ON_JOB_CLOSE, and define local Core restart/shutdown behavior applied to the former Mother Desktop-hosted Core.

**It is superseded for Stage 1.** Server Desktop does not start, host or supervise the Mother Core. Server process supervision, service lifecycle, restart policy, health checks and graceful shutdown belong to the server deployment specification. This ADR does not select the server OS, process supervisor or hosting provider.

A future Desktop Node or separately approved local runtime requires a new explicit topology/lifecycle decision; it must not be inferred from this ADR.

## 4. Replication semantics — retained with authority remapping

The versioned Operation Log + tombstones approach remains the accepted protocol direction for applicable replicated/user-owned data. CRDT remains deferred for later domain-specific evaluation.

The protocol is now client-to-server under the Stage 1 server-authoritative topology. The server validates and commits accepted operations. Client outboxes, caches and drafts are non-authoritative. Domain-specific merge rules remain required; do not apply generic whole-record last-write-wins to identity, permissions, security, entitlements, payments, ledger or task lifecycle.

Exact operation envelope, entity catalogue, conflict policy, queue limits, retention and cursor format must be defined by the API/Bridge and domain contracts.

## 5. Durable acknowledgement and retry — retained

An outbox operation may be removed only after a durable-commit acknowledgement for that specific operation. Delivery may be at-least-once; application must be idempotent. Retries, dead-letter/quarantine and reconciliation are required.

A transport receipt is not proof of durable commit. If acknowledgement is lost or the outcome is unknown, retry with the same idempotency identity or query authoritative status; do not duplicate a side effect. The server-side API contract must define the exact acknowledgement and reconciliation format.

## 6. Local data encryption — retained conditionally and mapped to client data

The SQLCipher full-database encryption target remains applicable to any client-side SQLite database that is retained for permitted cache, drafts, outbox or other explicitly approved local data, subject to the minimum-device acceptance gate. AES-GCM field-level encryption remains only an explicitly partial interim fallback where full-database encryption cannot yet be delivered; it must not be described as equivalent to full-database encryption.

This decision does not create an authoritative local Core or require a local SQLite database to contain server-owned state. Server-side PostgreSQL encryption, backup encryption and key management are separate server-storage requirements and must be specified in the server security/deployment design. Key custody and recovery must be documented; keys must not be stored beside encrypted data.

## 7. Agent isolation — retained with server placement

Restricted typed workers may remain bounded in-process only where their capabilities and resource scope are tightly constrained. Arbitrary code, shell, repository, network or tool access requires a separate process/container with explicit resource, filesystem, network and secret scopes.

Under Stage 1, bot containers and isolated workspaces are server runtime infrastructure hosted with Mother. An Agent is subordinate to Mother and does not own identity, policy, task truth or ledger state. Client-side worker execution is not implied by this decision.

## 8. Implementation status

All retained items are requirements, not evidence of implementation. The Implementation Register remains authoritative for executable status. The following historical assumptions must not be implemented for Stage 1:

- local Mother Core sidecar inside Server Desktop;
- loopback-only Server Desktop ↔ Mother Core primary connection;
- Tauri supervision of the server Mother Core;
- Windows Job Object lifecycle for the server Mother Core;
- local/server Core switching or laptop-offline authoritative operation.

Any later change to these superseded assumptions requires an explicit owner-approved ADR and canonical topology update.
