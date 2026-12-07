# ADR-0017 — Stage 1 / Target Architecture Phase Boundary

- **Status:** Accepted clarification by project owner
- **Date:** 2026-12-07
- **Decision owner:** Repository owner
- **Related:** ADR-0010–ADR-0016; README.md; docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md

## Context

The earlier draft of this ADR incorrectly treated the Stage 1 Windows Core Lite topology and the longer-term Mother Core topology as simultaneous, incompatible requirements. The owner clarified that they are decisions for different project phases.

Stage 1 exists to prove the Android ↔ Windows Desktop connection and the application on real hardware, without introducing a mandatory dependency on a separately hosted server or paid infrastructure. The longer-term architecture and the hierarchy between Core Lite and the full Mother Core are to be revisited after Stage 1 has been implemented and tested on a real device.

## Decision

1. **Stage 1 authority:** ADR-0010 and ADR-0011 remain the accepted Stage 1 decisions. Windows Desktop hosts the Python Core Lite business process and its SQLite store. Core Lite is the single Stage 1 authority for shared/project data, shared task lifecycle, device enrollment, permissions, accepted operations and durable receipts. Android is an authenticated client with device-local storage and a durable pending-operation outbox.
2. **No mandatory server dependency in Stage 1:** Android and Windows Desktop must be able to complete the Stage 1 integration and real-device acceptance tests without a separately hosted Mother Core, PostgreSQL, rented server or paid infrastructure. The Windows Core Lite host may be unavailable when the PC is off; shared operations then remain pending until reconnect.
3. **No split-brain:** Android does not become a second authority for shared data. Its cache, drafts and pending outbox are not authoritative shared state. A shared mutation becomes authoritative only after Core Lite validates and durably commits it.
4. **Bridge/API:** the authenticated Bridge is the transport and authorization boundary to the Stage 1 Core Lite host. It does not create a separate authority.
5. **Local-only domains:** Android's private vault, device settings, private notes/drafts and OS-authorized device state remain device-local unless a separate decision explicitly authorizes synchronization.
6. **Post-Stage-1 architecture checkpoint:** after the Android + Windows Desktop flow passes real-device testing, reopen the broader architecture decision on Core/Mother hierarchy, hosting and authority placement. At that checkpoint, compare the accepted long-term product architecture with Stage 1 evidence and decide the transition path. This ADR does not pre-approve or permanently cancel that later decision.
7. **Stage 2 infrastructure remains deferred:** this ADR does not authorize PostgreSQL, Redis/Valkey, Docker, cloud hosting, external model services or other Stage 2 infrastructure during Stage 1.

## Authority matrix for Stage 1

| Domain | Stage 1 authority | Client/local copy | Offline behavior |
|---|---|---|---|
| Shared project data, shared memory and tasks | Windows Core Lite | Android cache and drafts | Queue eligible operations; do not show as committed |
| Device enrollment, sessions and permissions | Windows Core Lite | Protected device key material | Privileged operations wait for reconnection |
| Operation journal, commit result and durable receipt | Windows Core Lite | Durable Android outbox | Retain until terminal acknowledgement |
| Model policy/configuration | Core Lite | Non-authoritative runtime cache | Model operation unavailable if no approved adapter exists |
| Android private vault, settings, notes/drafts and phone OS state | Android device | Device-local | Continue local functions; do not auto-sync |
| Desktop UI preferences and transient state | Desktop client | Local | Presentation-only behavior |

## Consequences and constraints

- ADR-0010 and ADR-0011 remain the operative Stage 1 authority and Core Lite profile decisions; this ADR clarifies their phase boundary rather than superseding them.
- The current Core Lite loopback implementation is a Stage 1 implementation artifact; it must still pass packaging, Bridge, pairing, sync, recovery and physical-device acceptance tests.
- A full production Mother Core and its final authority/hosting hierarchy remain a post-Stage-1 architecture decision.
- Business logic remains in Python/FastAPI Core. Do not move domain logic into Rust, React or Android.
- Preserve operation IDs, idempotency outcomes, tombstones, cursor semantics and audit provenance across any later migration.

## Stage 1 validation / exit gate

- Packaged Windows Core Lite starts and recovers without developer tooling.
- Android pairs with the Windows host through the authenticated Bridge.
- Android shared mutation is validated and durably committed exactly once by Core Lite, then acknowledged to Android.
- Android retains pending operations during host outage and reconciles them after reconnect.
- Device-local data remains local and secrets are not synchronized or logged.
- The complete flow passes on the reference physical Android device and supported Windows host.

Passing this gate triggers the post-Stage-1 architecture checkpoint; it does not automatically deploy or authorize a server-hosted Mother Core.

## Approval

- Owner clarification: the Stage 1 Core Lite topology is temporary and intentionally does not require a separately hosted server. The longer-term Core/Mother hierarchy is revisited after real-device Stage 1 testing.
- Owner decision recorded: accepted on 2026-12-07.
