# ADR-0011 — Windows Core Lite Profile

- **Status:** Accepted by project owner
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0010, ADR-0012–ADR-0015

## Context and requirements

This ADR preserves a lightweight Windows Core Lite profile solely as a development/test harness. It does not define the product's shared-data authority or a Stage 1 deployment. The authoritative product Core is the server-hosted Mother Core defined by ADR-0010.

## Decision

Windows Desktop has three bounded parts:

1. **Tauri 2 + React/TypeScript shell:** optional harness presentation and narrow OS integration; no product authority.
2. **Python 3.12 / FastAPI Core Lite:** isolated test/development process for exercising selected Core contracts and adapters; it is not the production Mother Core and cannot accept authoritative shared mutations.
3. **SQLite:** harness-local test persistence only. It must not be treated as the shared project database, authority store or silent failover.

Core Lite exposes only the narrow local interfaces required by development/test scenarios. It does not expose a product Bridge listener, accept Android production traffic or authenticate production owners/devices. The Mother Core Bridge/API and its TLS/pinning requirements are governed by the controlling server-authoritative architecture.

A harness-local queue may exercise durable operation semantics, but all shared accepted operations and authoritative ACKs belong to Mother Core. Redis is transient coordination only and never replaces the durable operation log. Harness data is disposable test state and is not promoted to shared authority.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Tauri shell + Python Core Lite + SQLite harness | Reuses Python Core contracts for isolated development/test | Must not be deployed or represented as product authority | Selected for dev/test harness only |
| Business logic in Rust | Single native binary | Creates second business Core and migration cost | Rejected |
| Server-hosted Mother Core + PostgreSQL | Product authority topology | Requires server deployment and operational evidence | Controlling product architecture (ADR-0010) |
| Presentation-only Desktop | Minimal | Cannot host shared service | Rejected |

## Component and license evidence

Python 3.12: https://www.python.org/ (PSF License). FastAPI: https://github.com/fastapi/fastapi (MIT). SQLite: https://sqlite.org/ (public domain). Tauri: https://github.com/tauri-apps/tauri (Apache-2.0 OR MIT). React: https://github.com/facebook/react (MIT). Exact package versions, bundled runtime artifacts and transitive licenses must be verified from lockfiles before release. No new dependency is authorized by this ADR.

## Consequences

**Positive:** permits isolated contract and adapter tests without duplicating or replacing the server-authoritative Mother Core.

**Trade-offs:** harness packaging and supervision add test-environment maintenance; harness-local SQLite is not representative of the authoritative PostgreSQL deployment.

**Security:** Core Lite is non-authoritative and isolated; no production identity/session authority, no production Bridge exposure, and no path from harness-local SQLite to shared data. Mother Core enforces owner/device/session/permission/operation policy.

**Resource/cost:** no mandatory PostgreSQL, Redis, Docker, model runtime or paid service.

## Validation and acceptance criteria

A clean development/test environment can start the harness reproducibly; harness data is isolated and disposable; tests demonstrate that no harness API or local store can bypass Mother Core authority; no production client silently falls back to Core Lite.

## Migration and exit strategy

The harness is not a migration predecessor or authority to be promoted. Product clients use the server-hosted Mother Core and PostgreSQL from the applicable deployment profile. Any harness fixture/export is test data only and must not be treated as production migration state.

## Approval

- Owner decision: Explicitly approved with the audit recommendations on 2026-12-06.
- Conditions: Core Lite remains dev/test-only, cannot host production authority or serve as a fallback; dependency additions require separate review.
