# ADR-0010 — Stage 1 Authority Model

- **Status:** Accepted by project owner; the former Windows Core Lite authority topology is superseded by the owner-approved server-authoritative topology recorded in ADR-0006/0007 and PRODUCT_SCOPE_FREEZE.md.
- **Date:** 2026-12-06; topology clarification 2026-12-15
- **Decision owner:** Repository owner
- **Related:** ADR-0006, ADR-0007, ADR-0011–ADR-0015

## Architecture-label clarification

“Stage 1” and “Stage 2” are architecture/deployment labels used to classify decisions and blocks. They are not project phases, delivery stages, priority gates, or a sequence in which one part of the project must finish before another. The project is developed as a whole; applicable work is evaluated in parallel, subject to explicit owner authorization and safety boundaries.

## Context and requirements

The authoritative GLAFIRA Mother Core is server-hosted. GLAFIRA Android and GLAFIRA Server Desktop are authenticated clients of that single authority. The previous Windows-hosted Core Lite + SQLite authority description is historical and is superseded. A Windows Core Lite harness may be used for development or tests only; it is not a product authority, production fallback, or alternate writer.

## Decision

**The server-hosted Mother Core is the sole authority for shared/project data.** The architecture uses a Python 3.12/FastAPI Mother Core with PostgreSQL as authoritative persistence. GLAFIRA Server Desktop is a Tauri 2 + React/TypeScript authenticated client with approved administration capabilities. GLAFIRA Android is an authenticated client with device-local storage and a durable pending-operation outbox.

The server validates and durably commits shared mutations. Android and Server Desktop caches, drafts and outboxes are non-authoritative. A client-side SQLite store, where used, is limited to permitted local cache, drafts and bounded outbox state; it is not a shared-data authority. No silent client-side or Windows Core Lite failover is permitted.

| Domain | Authority | Client/offline behavior |
|---|---|---|
| Shared project data, owner memory and shared tasks | Server-hosted Mother Core / PostgreSQL | Clients retain permitted local presentation/cache state; mutations remain pending until server acceptance |
| Owner/device identity, enrollment, sessions and permissions | Core-owned identity in Mother Core | Privileged operations require authenticated server validation |
| Android credential vault, private notes/drafts and device settings | Android device, within owner-approved local boundary | Remain local unless separately authorized for synchronization |
| Desktop UI preferences/cache | Server Desktop client | Local only |
| Operation journal, idempotency outcomes, durable ACKs and tombstones | Mother Core | Client outboxes retain unacknowledged operations and reconcile using stable operation identity |
| Model policy/configuration and accepted task lifecycle | Mother Core | Model/task operations follow Core policy and server availability |

## Architecture-label interpretation

The Stage 1 label identifies the server-authoritative Mother Core topology with Android and Server Desktop as authenticated clients. Stage 2 is a classification label for additional deployment/runtime capabilities of the same project architecture (for example, server-side model/runtime and operational profiles). Neither label implies a future migration from Windows Core Lite, a delivery sequence, or postponement of project work.

## Alternatives considered

| Alternative | Disposition | Reason |
|---|---|---|
| Server-hosted Mother Core + authenticated Android and Server Desktop clients | **Selected** | One server-authoritative owner/device/permission and shared-data boundary |
| Windows Core Lite + SQLite as shared authority | **Superseded / not current authority** | Historical local-host topology conflicts with the current owner-approved server-authoritative model |
| Two independent business cores | Rejected | Duplicated rules and ambiguous conflict authority |
| Client-side silent failover to local authority | Rejected | Creates split-brain and weakens revocation/permission guarantees |

## Component and license evidence

Python 3.12/FastAPI and PostgreSQL are the server-side architectural baselines. Tauri 2 + React/TypeScript is the Server Desktop client baseline. SQLite may be used only for permitted client-local cache/drafts/outbox or as a migration source, not as shared authority. Exact package pins, direct/transitive licenses, notices and artifact provenance remain subject to their own evidence review. The root project LICENSE is Apache-2.0; third-party audit is separate.

## Consequences

**Positive:** one server authority; consistent identity, permissions, operation acceptance and durable state across clients; no duplicated business authority or silent failover.

**Trade-offs:** shared operations depend on Mother Core availability and authenticated connectivity. Offline clients may retain permitted local functions and queue eligible operations but cannot claim shared acceptance or completion.

**Security/privacy:** LAN membership is not authentication. Bridge/API requests are authenticated, scoped and reauthorized by Mother Core. Client UI state is not an authorization boundary. Secrets never enter prompts, logs or synchronization payloads.

**Resource/cost:** the server host and its capacity remain subject to inventory and reproducible tests. This ADR does not select rented hosting, a cloud provider or a paid GPU service.

## Validation and acceptance criteria

Verify server restart/recovery; Android and Server Desktop authenticate as distinct clients; a shared mutation is committed once by Mother Core and reflected consistently; client-local drafts/cache remain usable within policy during outage; queued operations reconcile after reconnect with stable IDs/idempotency keys; no client or Core Lite process becomes a second writer; revocation and permission changes are enforced by the server.

## Migration and exit strategy

The former Windows Core Lite authority model is superseded, not a planned production migration target. Any retained Core Lite harness is non-authoritative and must use test data/contracts without production credentials or authority. Future changes to the server authority, persistence or client trust model require an explicit owner-approved ADR. Preserve operation IDs, idempotency outcomes, tombstones and audit provenance across any authorized migration.

## Approval

- Owner decision: the server-hosted Mother Core is the current shared authority; Android and Server Desktop are authenticated clients.
- The Stage 1 / Stage 2 terms are architecture labels only, not project phases or a work sequence.
- This ADR records architecture authority and does not claim that any runtime component is implemented or authorize code changes.
