# ADR-0009 — Mother Desktop and synchronization implementation refinements

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Android + Mother Desktop Stage 1

This ADR is incorporated as a dated normative refinement in [ADR-0007](0007-core-server-bridge-security-release-decisions.md#owner-approved-implementation-refinements-2026-12-04--adr-0009). The detailed requirements are kept in that section to avoid maintaining two competing copies.

Owner-approved decisions:
1. Mother Desktop frontend: React + TypeScript + Vite, Zod, TanStack Query, React Hook Form (or reviewed equivalent), routing, design tokens, accessibility baseline, and Vitest/Testing Library/Playwright/MSW.
2. Mother ↔ local Core: loopback HTTP bound to 127.0.0.1 plus SSE for initial streaming; WebSocket only for a demonstrated bidirectional need; randomized high port, short-lived per-run secret, Origin/Host validation, request/rate limits and health endpoints.
3. Windows Mother Core: Tauri-supervised user-session sidecar; no Windows Service in MVP; Job Object with KILL_ON_JOB_CLOSE, graceful shutdown and bounded restart. A future always-on Desktop Node is a separate opt-in role.
4. Stage 1/MVP replication: versioned Operation Log + tombstones; CRDT deferred for later domain-specific evaluation.
5. Outbox deletion: only after a per-event durable-commit ACK. Delivery is at-least-once; application is idempotent; retries, dead-letter/quarantine and reconciliation are required.
6. SQLite encryption: SQLCipher + Room is the full-database target behind a minimum-device acceptance gate. AES-GCM field-level encryption is an explicitly partial interim fallback.
7. Agent isolation: restricted typed workers may remain bounded in-process; arbitrary code, shell, repository, network or tool access requires a separate process/container with resource, filesystem, network and secret scopes.

These decisions are requirements, not evidence of implementation. The Implementation Register remains authoritative for implementation status.
