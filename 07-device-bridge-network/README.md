# 07. Device Bridge & Network

**Status: draft.** Connects trusted devices and synchronizes data/state across local and remote networks.

## Packages
07.01 Device communication — Android–Windows, Android–iOS, Windows–Windows, pairing/trust.
07.02 Network — LAN, remote access, NAT traversal and intermittent links.
07.03 Synchronization — messages, files, application state and conflict resolution.
07.04 Remote control — command channel, connection monitoring, secure disconnect and consent.

## Candidate research
[Syncthing](https://github.com/syncthing/syncthing), [libp2p](https://github.com/libp2p/go-libp2p), [WebRTC](https://github.com/webrtc-mirror/webrtc), [Headscale](https://github.com/juanfont/headscale), [Matrix Synapse](https://github.com/matrix-org/synapse).

Audit mobile background limits, NAT traversal, end-to-end encryption, pairing UX, offline behavior, data conflicts and operating cost.


## Ownership boundary with WS03 and WS08

WS07 owns device pairing, authenticated transport, sync cursors, change delivery, reconnect and conflict metadata. WS03 owns memory/knowledge semantics, provenance, retention and deletion. WS08 owns persistence, backup manifests, integrity, retention and restore verification. Synchronization is not backup; transport does not decide data retention or authorization.


## Current owner-approved Stage 1 client/server profile

The Stage 1 topology defined by the 2026-12-05 owner-approved supersession sections in ADR-0005, ADR-0006 and ADR-0007 has exactly two user-facing applications: **GLAFIRA Android** and **GLAFIRA Server Desktop**. Both are authenticated clients of one server-hosted, server-authoritative GLAFIRA Mother Core. Server Desktop provides ordinary desktop workflows plus approved administration interfaces; it does not host, start or supervise a local Mother Core.

- **Transport:** clients use the authenticated, encrypted, versioned Bridge/API boundary to communicate with server-hosted Mother. Bridge transports and synchronizes operations; it does not issue identity, authorization or domain authority. Exact endpoints, wire schemas, authentication/session details, cursors and streaming choices belong to the owning API/Bridge contracts and remain implementation specifications, not assumptions in this workstream README.
- **Offline behavior:** clients may retain permitted presentation state, cached read-only data, drafts and durable pending outbox operations. Server-dependent work remains pending/unavailable during an outage. Neither client starts a local authoritative Mother or silently takes over server authority.
- **Authority:** server-hosted Mother is authoritative for server identity, device trust, permissions, task lifecycle, memory/project data, synchronization journal and other server-owned domain state. Domain-specific merge/conflict rules apply; neither client wins merely because it is a desktop endpoint or has a later wall-clock timestamp.
- **Android outbox:** the owner-approved initial 1 MiB configurable limit and queue-full warning/blocking/preservation behavior apply to Android only. At capacity, block only new changes that require synchronization; preserve all already queued operations and unrelated local functionality. No equivalent Server Desktop outbox limit is approved.
- **Journal:** the full synchronization journal is server-owned and retains the owner-approved 90-day, no-archive policy unless separately revised. Reject or redact credentials, API keys and other secrets before durable journal persistence. Android keeps only the operational outbox/retry state needed for delivery, not a second full synchronization history.
- **Delivery:** use at-least-once delivery with stable operation identities and idempotent receiver processing. The sender removes an operation only after a per-event acknowledgement confirms the receiver's durable commit; a transport receipt is not a durable ACK. A verified durable terminal rejection instead moves the operation into a separate durable, user-visible rejected/quarantine store and releases active outbox capacity only after that local move commits; rejected operations are not auto-deleted. Unknown outcomes remain pending for safe retry/reconciliation.
- **Reconnect and visibility:** clients resume safe reconciliation after connectivity returns. Errors and conflicts must be visible; successful delivery may be represented by ordinary status. Queue-capacity visibility and exact client UI placement are defined by the relevant Android and Server Desktop UI contracts, not by the former Mother-Desktop-only display rule.

The detailed synchronization semantics are in [Client ↔ Server Synchronization Semantics](../docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md). This workstream description is a specification, not evidence that pairing, transport, authentication or synchronization is implemented.

## Historical Android + Mother Desktop local test profile — superseded for Stage 1

The former 2026-12-04 test proposal connected Android on the phone to Mother Desktop on the Windows laptop, with two local Core/SQLite authorities, laptop-offline operation, Mother Desktop conflict preference and the full journal stored on Mother Desktop. This profile is retained only as decision history in [ADR-0005](../docs/architecture/adr/0005-android-mother-desktop-sync-policy.md). It is not a Stage 1 deployment, authority, backup or synchronization requirement. The retained 1 MiB Android outbox and 90-day journal policies are mapped to Android and server storage respectively by the current supersession.
