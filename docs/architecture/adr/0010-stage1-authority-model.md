# ADR-0010 — Stage 1 Authority Model

- **Status:** Accepted by project owner
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0011–ADR-0015; ADR-0006/0007

## Context and requirements

Stage 1 must prove the Android + Windows Desktop connection on available hardware, without a separate powerful server or paid infrastructure. The previous server-hosted topology adds infrastructure before the client link is proven. Shared data still requires one clear authority and a safe Stage 2 migration path.

## Decision

**Windows Desktop hosts Core Lite.** The product consists of a Tauri 2 + React/TypeScript UI shell, a separate Python 3.12/FastAPI Core Lite business process, SQLite owned by Core Lite, and Android as an authenticated client with device-local storage and a durable pending-operation outbox.

Core Lite is authoritative in Stage 1 for shared/project data, shared memory, shared task lifecycle, device enrollment, permissions, accepted operations and operation receipts. Android is authoritative only for explicitly device-local data (local credential vault, private notes/drafts, device settings and Android OS-authorized state). Android cache is not shared authority. A shared mutation becomes authoritative only after Core Lite validates and durably commits it.

| Domain | Stage 1 authority | Offline behavior |
|---|---|---|
| Shared project data, shared memory, shared tasks | Windows Core Lite | Android queues eligible operations; no local authority promotion |
| Device enrollment, sessions, permissions | Windows Core Lite | Privileged operations wait until reconnected |
| Android vault, private notes/drafts, device settings | Android device | Remain local unless separately approved for sync |
| Desktop UI preferences/cache | Desktop client | Local |
| Operation journal and durable receipts | Windows Core Lite | Android retains unacknowledged operations |
| Model policy/configuration | Core Lite | Model operations unavailable if no approved adapter exists |

Stage 2 moves shared authority to the full Mother Core and PostgreSQL. Domain interfaces and operation semantics remain stable; persistence, identity and queue adapters change.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| Windows Core Lite host + Android client | Fits current hardware; one shared authority | Shared operations depend on Desktop host availability | Selected for Stage 1 |
| Two independent business cores | Both devices appear autonomous | Duplicated rules and ambiguous conflict authority | Rejected |
| Full server-hosted Mother before client integration | Final topology earlier | Infrastructure/capacity prerequisite delays integration | Deferred to Stage 2 |
| Do nothing | Lowest immediate effort | Does not prove the product connection | Rejected |

## Component and license evidence

Python 3.12/FastAPI and Tauri 2/React remain the accepted baselines. SQLite is accessed through Python's standard-library sqlite3 module; SQLite is public domain. No new dependency, paid service, hosted database or rented server is selected. Exact package pins and direct/transitive licenses remain subject to repository lockfiles and license checks.

## Consequences

**Positive:** one Stage 1 business authority; no duplicate Rust business core; direct Android/Desktop integration; explicit Stage 2 adapter replacement.

**Trade-offs:** shared operations require Windows Core Lite to be running; Windows sleep, firewall and LAN reachability become acceptance concerns; SQLite is a single-host store.

**Security/privacy:** LAN membership is not authentication. Only the authenticated Bridge listener is exposed; UI/admin APIs remain loopback-only. Pairing and operation authorization follow ADR-0013. Secrets never enter prompts, logs or sync payloads.

**Resource/cost:** Core Lite runs without LLM, PostgreSQL, Redis, Docker, GPU or paid services.

## Validation and acceptance criteria

Verify Core Lite restart/recovery; Android mutation committed exactly once and reflected in Desktop; Android local-only functions during host outage; pending shared mutations reconcile after reconnect; no parallel business rules in Rust or Android; Windows firewall/sleep/restart behavior on supported test builds.

## Migration and exit strategy

Stage 2 replaces SQLite with PostgreSQL and moves authority to Mother Core. Tauri remains a client. Bridge endpoint/trust bootstrap changes behind adapters. Migration preserves operation IDs, idempotency outcomes, tombstones and audit provenance.

## Approval

- Owner decision: Explicitly approved with the audit recommendations on 2026-12-06.
- Conditions: Supersedes conflicting Stage 1 host/topology assumptions in ADR-0006, ADR-0007 and ADR-0009. This is an architecture decision, not implementation evidence.
