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
