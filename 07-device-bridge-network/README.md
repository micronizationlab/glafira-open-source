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


## Current owner-approved Android ↔ Mother Desktop test profile

The first integration test connects exactly two applications: GLAFIRA Android on the phone and GLAFIRA Mother Desktop on the Windows laptop. Each retains its own local core/runtime and SQLite. No third GLAFIRA Server application is required for this profile.

- Transport: the selected REST + WebSocket approach through Bridge.
- Offline: Android continues local operation while Mother Desktop is unavailable; eligible outbound changes remain in its local queue.
- Authority: Mother Desktop wins conflicts for explicitly shared/synchronized records regardless of timestamps. Android-only local data remains local.
- Queue: initial 1 MiB, owner-adjustable; warn near capacity; at capacity block only new synchronization-dependent changes and preserve queued work.
- Journal: full history only on Mother Desktop, 90-day retention, automatic deletion without archive. Android keeps operational delivery/retry state only.
- Notifications: errors and conflicts only; successful sync is shown as ordinary status.
- Queue visibility: Mother Desktop only.
- Trigger: automatic reconnect/sync; no manual “Synchronize now” control.

The full normative decision and acceptance criteria are in [ADR-0005](../docs/architecture/adr/0005-android-mother-desktop-sync-policy.md). This workstream description is a specification, not evidence that pairing, transport, authentication or synchronization is implemented.