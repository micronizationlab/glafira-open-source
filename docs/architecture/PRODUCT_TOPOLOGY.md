# GLAFIRA Product Topology

**Status:** canonical product and authority boundaries governed by owner-accepted ADR-0010–ADR-0016.
**Current topology:** server-hosted Mother Core; Android and GLAFIRA Server Desktop are authenticated clients.
**Active delivery scope:** WS00–WS12. WS13–WS16 remain frozen until v1.0.

This document defines product and authority boundaries. It does not claim that specified components are implemented.

## Stage 1 topology — server-authoritative Mother Core

Stage 1 uses one server-hosted **GLAFIRA Mother Core** as the sole authority for shared data, identity, permissions, task lifecycle and accepted operations. Android and GLAFIRA Server Desktop are authenticated clients of that same Core.

- **GLAFIRA Mother Core:** server-hosted Python 3.12 / FastAPI modular monolith. The owner's own computer is the initial physical server node; a rented VPS or paid public-cloud host is not required or selected. The exact server OS, CPU/GPU/RAM/storage and process supervisor remain open for inventory and reproducible capacity tests. Mother Core owns shared domain logic, policy enforcement, identity/session authority, durable task and operation state, audit and accepted receipts.
- **PostgreSQL:** authoritative durable persistence for Mother Core. No client or Windows harness is a second writer.
- **GLAFIRA Desktop (Server Desktop):** Windows Tauri 2 + React/TypeScript authenticated client. It provides user experience and approved administration interfaces; it does not host or replace the product Mother Core.
- **GLAFIRA Android:** native Kotlin authenticated client. It owns only explicitly device-local data, protected local credentials, private notes/drafts, permitted cache and a bounded durable outbox.
- **Bridge/API:** authenticated, versioned transport between clients and Mother Core. It transports requests and receipts but does not grant identity, permissions or authority.
- **Redis/Valkey:** optional transient coordination only where justified; never the durable source of truth.
- **Windows Core Lite:** isolated development/test harness only. Its Python/FastAPI and SQLite implementation may exercise selected contracts but is not a product authority, production fallback, Android server or alternate writer.

Stage labels classify architecture and deployment capabilities; they do not prescribe a migration from Windows Core Lite. Core Lite is not the predecessor of the production authority.

## Authority and outage behavior

- Mother Core owns shared projects, shared memory, global task lifecycle, owner/device enrollment, sessions, permissions, accepted operations, idempotency outcomes, durable receipts and tombstones.
- PostgreSQL is the durable source of truth for shared product state.
- Android owns its owner-only local credential vault, local settings, private notes/drafts and explicitly device-local state. Its SQLite stores, where used, are local-only.
- Server Desktop owns only permitted UI preferences, presentation cache and local UI state. It cannot commit shared business state without Mother Core.
- Client SQLite is restricted to permitted cache, drafts and bounded outbox state. Core Lite SQLite contains disposable development/test data only.
- When Mother Core is unreachable, clients may continue permitted device-local functions and retain eligible operations in their bounded outboxes. Shared mutations remain pending; no client or Core Lite process becomes a second authority.
- Reconnect uses stable operation IDs/idempotency keys, server-side authorization revalidation, durable receipts, tombstones and domain-specific conflict rules. No generic last-write-wins and no silent authority failover.
- A transport response alone is not proof of durable server commit.

## Product groups

The product family has five logical groups; this does not imply five independently deployed services or five Stage 1 applications.

| Product group | Form / current status | Primary responsibility | Does not own |
|---|---|---|---|
| GLAFIRA Mobile | Android authenticated client | Mobile interaction, owner-only local vault, OS-authorized phone operations, device settings, permitted cache/drafts, bounded outbox and authenticated Mother Core requests | Shared-data authority, global task truth, policy authority or Agent host privileges |
| GLAFIRA Server Desktop | Windows authenticated client | Desktop experience, navigation, approved OS integration and privileged administration UI for the server-hosted Mother Core | A local business Core, shared-data authority or silent local failover |
| GLAFIRA Mother | Server-hosted product Core | Shared orchestration, durable task lifecycle, identity/policy and authoritative domain services backed by PostgreSQL | Client presentation or local device-only state |
| GLAFIRA Mother Console | Administration capabilities integrated into Server Desktop | Owner-approved administration of the server-hosted Core | Separate Stage 1 app identity, signing identity, credential store or update channel |
| GLAFIRA Agent | Conditional/future runtime | Scoped, expiring and policy-approved work in isolated workspaces after its own gates | Identity authority, policy issuance, global task truth or self-granted privileges |

## Identity and trust model

Use **Owner → Device → Session → Permission → Operation**.

- Mother Core owns and validates owner/device enrollment, session issuance, revocation and permission decisions.
- Android installation identity uses a random installation ID and Ed25519 key pair; the private key remains in Android Keystore.
- Server Desktop authenticates to Mother Core through its approved client identity/session boundary; privileged administration actions are checked by Core.
- Pairing is owner-initiated and binds the intended device to the server-side identity record using proof of possession.
- Authenticated TLS and the owner-approved certificate/key pinning lifecycle are required for remote Bridge/API exposure. LAN presence never grants trust.
- Sessions are short-lived, revocable and bound to owner/device/scopes. Permissions are default-deny and rechecked by Mother Core when an operation is applied.
- Revocation blocks future server-authoritative operations; queued offline operations are reauthorized on reconnect.

## Five logical planes

These planes describe responsibility, not mandatory microservices.

| Plane | Responsibility | Boundary |
|---|---|---|
| Core | Server-hosted Mother Core + PostgreSQL | Sole shared authority |
| Bridge | Authenticated transport, pairing and synchronization | Transports versioned messages; grants no authority |
| Clients | Android and Server Desktop | Presentation, device-local state and permitted queued operations |
| Intelligence | Mandatory Model Router and the three owner-selected server-side autonomous language model runtimes | Model output is untrusted and cannot authorize side effects; exact model revisions, runtime and capacity follow their approved decisions and deployment gates |
| Commercial Network | Token/VPN/B2B domains | Frozen until v1.0 and explicit scope reopening |

## Product-to-workstream ownership

| Product / boundary | Primary WS responsibilities |
|---|---|
| Android client | WS02 optional local inference, WS03 device-local data, WS04 durable client outbox, WS06 device identity/key storage, WS07 Bridge client, WS08 encrypted local backup/export, WS09 Android UI, WS11 client diagnostics, WS12 Android release |
| Server Desktop client | WS05 typed administration/integration interfaces, WS06 client identity/session, WS07 Bridge/API client, WS09 desktop UI, WS11 diagnostics, WS12 Windows packaging and client lifecycle |
| Server-hosted Mother Core | WS01 domain/application Core, WS03 shared PostgreSQL data, WS04 durable task/operation lifecycle, WS05 typed integrations, WS06 owner/device/session authority, WS07 authenticated Bridge/API, WS08 server backup/restore, WS11 diagnostics, WS12 server deployment/operations |
| Windows Core Lite harness | Development/test fixtures and adapter/contract tests only; no product authority or production credentials |
| Agent runtime | Conditional scoped execution only after identity, sandbox, resource, revocation and lifecycle gates |

## Implementation status and open boundaries

The accepted architecture is not proof of implementation. The current repository contains a Windows Core Lite + SQLite codebase and Tauri supervision path that are retained as development/test harness evidence. They must not be represented as the production Mother Core, a production Bridge server or a fallback authority.

The production server-hosted Mother Core runtime, PostgreSQL persistence integration, server deployment profile, operational backup/restore and production client-to-server acceptance remain separate implementation work unless verified in the current Implementation Register. Existing Android identity, outbox and Bridge client code is evidence of client-side primitives, not proof of complete production connectivity or owner-device acceptance. Android TLS/certificate changes remain gated by the required Owner security inputs.

## Explicit non-goals and invariants

- No authoritative Core Lite or SQLite shared-data store in production.
- No independent authoritative Core on Android or inside the Tauri renderer.
- No silent local-to-server or server-to-local authority failover.
- No Bridge/API permission authority; Core checks every privileged operation.
- No separate Stage 1 Mother Console application.
- No model may authorize side effects or become a dependency of deterministic identity, policy or durable-operation authority. The three owner-selected server model profiles are active product scope; arbitrary additional model fleets, unapproved external APIs, Kubernetes and microservices are not authorized by this topology.
- No automatic activation of frozen WS13–WS16 or RRS functions.

See [ADR index](adr/README.md), [ADR-0010](adr/0010-stage1-authority-model.md), [ADR-0011](adr/0011-core-lite-profile.md), [ADR-0012](adr/0012-offline-sync-protocol.md), [ADR-0013](adr/0013-device-pairing-and-session-model.md), [ADR-0014](adr/0014-model-router-boundary.md), [ADR-0015](adr/0015-temporary-component-policy.md), [ADR-0016](adr/0016-stage1-owner-authentication-cryptography.md), [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md), [Product Scope Freeze](PRODUCT_SCOPE_FREEZE.md), [README](../../README.md) and [Implementation Register](../IMPLEMENTATION_REGISTER.md).
