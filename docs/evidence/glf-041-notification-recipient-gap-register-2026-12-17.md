# GLAFIRA 041 — notification event and recipient mapping gap register

**Inspection date:** 2026-12-17.

## Accepted delivery policy

- Recipient snapshot is captured at event time.
- Mother Core polling is the only delivery transport.
- Retry uses exponential backoff with full jitter and a six-hour cap.
- Obligations expire after seven days.
- Delivery and acknowledgement states remain separate.

## Missing source mapping

The inspected IdentityStore and Bridge TLS source has no direct NotificationOutbox call. The outbox helper does not define which Devices should receive each event.

| Event family | Source transitions | Recipient rule | Current disposition |
|---|---|---|---|
| Device claim | Device submits a pending claim | Not specified | Open |
| Device approval/revocation | Owner changes trust state | Not specified | Open |
| Capability grant/revoke | Owner changes Device grants | Not specified | Open |
| Device session lifecycle | Device session issued/renewed/revoked | Not specified | Open |
| Owner login/logout/recovery | Owner authentication and recovery | Not specified | Open |
| Bridge TLS lifecycle | Stage/activate/disable/restore/retire | Not specified | Open |

Before integration, define whether a notification is required, exact event-time recipients and exclusions, stable source identity, safe message/reference, failure behavior, replay and revocation behavior. Do not infer “all trusted Devices” or substitute a poll-time Device list for the event-time snapshot. Never include tokens, proofs, keys or private metadata.

This register does not set recipients or create runtime obligations. No production durability or transaction claim. PR #899 remains Draft; 047 and 042 remain paused.
