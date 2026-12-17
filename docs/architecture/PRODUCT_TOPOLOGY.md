# GLAFIRA Product Topology

**Status:** canonical product boundaries governed by owner-accepted ADR-0010–ADR-0016 (2026-12-06).
**Active delivery scope:** WS00–WS12. **WS13–WS16 remain frozen until v1.0.**
**Stage 1 user-facing applications:** GLAFIRA Android and GLAFIRA Server Desktop.

This document defines product and authority boundaries. It does not claim that specified components are implemented.

## Stage 1 topology — Windows Core Lite + Android client

Stage 1 is a local Windows-hosted integration test build. It does **not** require a separate server, rented infrastructure, PostgreSQL, Redis, Docker, Ollama or an LLM.

- **GLAFIRA Server Desktop:** Windows application built with Tauri 2 + React/TypeScript. It provides the UI, navigation, narrow OS integration and lifecycle supervision for Core Lite.
- **Windows Core Lite:** separate Python 3.14.11 / FastAPI process hosted on the same Windows computer. It owns shared business logic, policy checks, durable task/operation state and SQLite persistence. It is the sole Stage 1 shared-data authority.
- **SQLite:** durable store owned exclusively by Core Lite. Neither the renderer nor Android accesses the database directly.
- **GLAFIRA Android:** authenticated client. It owns only explicitly device-local data and a bounded durable outbox; queued work does not become authoritative until Core Lite validates and commits it.
- **Bridge:** authenticated Android-to-Core Lite transport boundary. The Core Lite listener remains loopback-only until the ADR-0013 pairing, TLS/pinning, authorization and LAN exposure requirements are implemented and verified.

The Core Lite profile is temporary. Stage 2 replaces its persistence/identity/transport adapters with full Mother Core and PostgreSQL without changing domain semantics.

## Stage 2 target

After Stage 1 acceptance, the full **GLAFIRA Mother Core** becomes the shared authority with PostgreSQL as durable source of truth. Redis/Valkey may provide ephemeral coordination only. Ollama and approved Qwen server models are Stage 2 capabilities behind the mandatory Model Router. This target does not create a third user-facing application.

## Authority and outage behavior

- Core Lite owns shared projects, shared memory, task lifecycle, device enrollment, permissions, accepted operations and durable receipts in Stage 1.
- Android owns its owner-only local credential vault, local settings, private notes/drafts and explicitly device-local state.
- Android's bounded outbox retains unacknowledged operations until a per-operation durable ACK is verified. The configured aggregate outbox budget is 1 MiB; queue-full behavior is explicit. A transport response alone is not a durable ACK.
- When Windows/Core Lite is unavailable, Android may continue device-local functions and optional explicitly local inference. Shared mutations remain pending; the phone does not become a second shared Core.
- Server Desktop and Core Lite are on the same Windows host. If Core Lite is unavailable, the shell may show diagnostics but must not claim shared operations completed.
- Reconnect uses stable operation IDs/idempotency keys, authorization revalidation, durable ACKs, tombstones and domain-specific conflict rules. No generic last-write-wins.

## Product groups

The product family has five logical groups; this does not imply five independently deployed services or five Stage 1 applications.

| Product group | Form / Stage 1 status | Primary responsibility | Does not own |
|---|---|---|---|
| GLAFIRA Mobile | Android Stage 1; iOS later/frozen | Mobile interaction, owner-only local vault, OS-authorized phone operations, device settings, permitted cache/drafts, bounded outbox and authenticated Core Lite requests | Shared-data authority, global task truth, policy authority or Agent host privileges |
| GLAFIRA Desktop | Windows client codebase; Stage 1 ships as Server Desktop | Desktop user experience, navigation and permitted OS integration; Server Desktop additionally hosts/supervises Core Lite and exposes its approved local administration UI | A second business Core in Rust/React or a separate server authority |
| GLAFIRA Mother | Stage 2 full Core target | Successor to Core Lite: shared orchestration, durable task lifecycle, identity/policy and authoritative domain services backed by PostgreSQL | Stage 1 runtime dependency |
| GLAFIRA Mother Console | Not a separate Stage 1 application | Historical concept; approved administration functions are integrated into Server Desktop for Stage 1 | Separate app identity, signing identity, credential store or update channel |
| GLAFIRA Agent | Conditional/future runtime | Scoped, expiring and policy-approved work in isolated workspaces after its own gates | Identity authority, policy issuance, global task truth or self-granted privileges |

## Identity and trust model

Use **Owner → Device → Session → Permission → Operation**.

- Owner setup is local to Core Lite in Stage 1; no mandatory email/phone identity provider is required.
- Android installation identity uses a random installation ID and Ed25519 key pair; private key stays in Android Keystore.
- Pairing is owner-initiated in Server Desktop using a short-lived QR challenge and proof of possession.
- LAN presence never grants trust. Authenticated TLS with pairing-time certificate/key pinning is required before LAN Bridge exposure.
- Sessions are short-lived, revocable and bound to owner/device/scopes. Permissions are default-deny and rechecked by Core Lite when an operation is applied.
- Revocation blocks future server-authoritative operations; queued offline operations are reauthorized on reconnect.

## Five logical planes

These planes describe responsibility, not mandatory microservices.

| Plane | Responsibility | Boundary |
|---|---|---|
| Core | Stage 1: Python Core Lite + SQLite; Stage 2: Mother Core + PostgreSQL | Sole shared authority for the active stage |
| Bridge | Authenticated transport, pairing and synchronization | Transports versioned messages; grants no authority |
| Clients | Android and Server Desktop | Presentation, device-local state and permitted queued operations |
| Intelligence | Mandatory Model Router and optional approved adapters | Model output is untrusted and cannot authorize side effects |
| Commercial Network | Token/VPN/B2B domains | Frozen until explicit v1.0 scope reopening |

## Product-to-workstream ownership

| Product / boundary | Primary WS responsibilities |
|---|---|
| Android client | WS02 optional local inference, WS03 device-local data, WS04 durable client outbox, WS06 device identity/key storage, WS07 Bridge client, WS08 encrypted local backup/export, WS09 Android UI, WS11 client diagnostics, WS12 Android release |
| Server Desktop + Core Lite | WS01 domain/application Core, WS03 shared SQLite data, WS04 durable task/operation lifecycle, WS05 typed integrations, WS06 owner/device/session authority, WS07 authenticated Bridge, WS08 Core Lite backup/restore, WS09 desktop UI, WS11 diagnostics, WS12 Windows packaging/supervision |
| Stage 2 Mother Core | PostgreSQL authority, server inference/runtime, multi-node execution and server deployment after Stage 1 acceptance |
| Agent runtime | Conditional scoped execution only after identity, sandbox, resource, revocation and lifecycle gates |

## Implementation status and open boundaries

The accepted architecture is not proof of implementation. Current Core Lite is loopback-only. Android LAN pairing, TLS pinning, device-issued sessions, Android Bridge client, durable Android outbox, full synchronization, QR UX and end-to-end reconnect remain unimplemented until evidenced in the Implementation Register.

The Stage 1 Core Lite process must start without PostgreSQL, Redis/Valkey, Docker, a model runtime or external APIs. Keep domain logic independent of SQLite and local identity adapters so Stage 2 migration is testable. Do not add dependencies or expose LAN endpoints outside the accepted security boundary.

## Non-goals

- No server-hosted Mother Core/PostgreSQL/Ollama dependency in Stage 1.
- No independent authoritative Core on Android or inside the Tauri renderer.
- No local-to-server silent authority failover.
- No separate Stage 1 Mother Console application.
- No microservice split without measured need and an ADR.
- No WS13–WS16 implementation before v1.0 and explicit reopening.

See [ADR index](adr/README.md), [ADR-0010](adr/0010-stage1-authority-model.md), [ADR-0011](adr/0011-core-lite-profile.md), [ADR-0012](adr/0012-offline-sync-protocol.md), [ADR-0013](adr/0013-device-pairing-and-session-model.md), [ADR-0014](adr/0014-model-router-boundary.md), [ADR-0015](adr/0015-temporary-component-policy.md), [ADR-0016](adr/0016-stage1-owner-authentication-cryptography.md), [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md) and [Product Scope Freeze](PRODUCT_SCOPE_FREEZE.md).
