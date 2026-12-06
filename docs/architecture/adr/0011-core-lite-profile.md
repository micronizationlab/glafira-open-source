# ADR-0011 — Windows Core Lite Profile

- **Status:** Accepted by project owner
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0010, ADR-0012–ADR-0015

## Context and requirements

Desktop must host the Stage 1 business Core without duplicating domain logic in Rust. The available equipment and current milestone do not justify the complete Stage 2 server stack.

## Decision

Windows Desktop has three bounded parts:

1. **Tauri 2 + React/TypeScript shell:** presentation, navigation, narrow OS integration and Core Lite process lifecycle. No authoritative business rules.
2. **Python 3.12 / FastAPI Core Lite:** domain/application services, policy checks, Bridge API, durable operation handling, Model Router boundary and orchestration. Separate process, not inside the WebView.
3. **SQLite:** durable local storage owned exclusively by Core Lite, with explicit schema migrations and transactional writes. Neither renderer nor Android accesses the database directly.

Core Lite exposes loopback APIs for the Desktop UI and a separately authenticated Bridge listener for Android over the local network. Pairing, TLS/pinning and listener exposure follow ADR-0013. Core Lite must start without PostgreSQL, Redis/Valkey, Docker, an LLM or external API access.

The Stage 1 LocalTaskQueue is SQLite-backed and durable, not an in-memory-only queue. Redis/Valkey is not required and is not a substitute for durable operation history. Domain services depend on ports/interfaces, not directly on SQLite, local identity storage or model runtime.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Tauri shell + Python Core Lite + SQLite | Reuses Python Core direction; one business layer | Requires packaging/supervision of Python | Selected |
| Business logic in Rust | Single native binary | Creates second business Core and migration cost | Rejected |
| Full Stage 2 stack now | Closer to final deployment | Adds infrastructure before proving Android/Desktop | Deferred |
| Presentation-only Desktop | Minimal | Cannot host shared service | Rejected |

## Component and license evidence

Python 3.12: https://www.python.org/ (PSF License). FastAPI: https://github.com/fastapi/fastapi (MIT). SQLite: https://sqlite.org/ (public domain). Tauri: https://github.com/tauri-apps/tauri (Apache-2.0 OR MIT). React: https://github.com/facebook/react (MIT). Exact package versions, bundled runtime artifacts and transitive licenses must be verified from lockfiles before release. No new dependency is authorized by this ADR.

## Consequences

**Positive:** one business-rule implementation; Core Lite is independently testable; UI shell remains replaceable.

**Trade-offs:** Python runtime packaging and process supervision are required; shared service is unavailable when the host is off; SQLite is a single-host database.

**Security:** Core Lite alone accesses SQLite. Use narrow typed APIs; no arbitrary shell/filesystem commands. Validate every Android operation at Core boundary.

**Resource/cost:** no mandatory PostgreSQL, Redis, Docker, model runtime or paid service.

## Validation and acceptance criteria

A clean Windows install starts packaged Core Lite without developer Python; Core Lite initializes/migrates atomically and survives restart; renderer cannot bypass Core authorization or access DB; Android and Desktop call the same domain services; no parallel Rust task/memory/permission implementation.

## Migration and exit strategy

Stage 2 swaps SQLite for PostgreSQL, local queue persistence for the durable server task/operation store, and local identity/pairing for central Mother identity. Tauri remains a client. Versioned export/import preserves IDs, receipts, tombstones and audit metadata.

## Approval

- Owner decision: Explicitly approved with the audit recommendations on 2026-12-06.
- Conditions: Core Lite is the only Stage 1 business Core on Windows; dependency additions require separate review.
