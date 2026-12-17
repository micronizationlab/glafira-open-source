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


## Superseding correction — after PRs #964, #979, #982 and #1025

**Inspected main:** c5f8428c078b1a3fe2d214026adb17366367380c. The broad open rows in section 2 are historical candidate gaps and are superseded by the accepted Owner policy and merged Core Lite implementation.

### Accepted notification source mapping

| Source event | Recipient snapshot | Current implementation/evidence |
|---|---|---|
| Owner recovery started | All Devices that are trusted at the recovery-start event transaction | #964 writes the AUTHORITY Audit event and NotificationOutbox snapshot through the same caller-owned SQLite connection |
| Owner recovery completed | All Devices that are trusted at the recovery-completion event transaction | #964 writes the AUTHORITY Audit event and NotificationOutbox snapshot through the same caller-owned SQLite connection |
| Device claim, approval, grant changes, Device session issue/renew/revoke, Owner login/logout, Desktop handoff and Bridge TLS | No notification requirement accepted in the Owner packet | Do not infer recipients or add outbox calls for these event families |

### Delivery and revocation behavior

- Polling is authenticated through Mother Core and bound to the exact Device identity captured in the event-time snapshot.
- ACK is bound to the same exact Device ID and obligation ID. A different Device cannot poll or ACK another Device's obligation.
- A revoked Device cannot poll or ACK. Existing obligations are never redirected to a replacement Device identity.
- The outbox keeps delivery status (\`pending\`, \`delivered\`, \`expired\`, \`revoked\`) separate from acknowledgement status (\`pending\`, \`acknowledged\`). Revocation changes only delivery status for the exact Device's pending/delivered unacknowledged obligations; it does not mark them acknowledged or rewrite already acknowledged rows.
- The fixed seven-day expiry is measured from event creation and is not extended by retry, delivery or revocation.
- The exact terminal reconciliation timing beyond the current state transition remains open only if the Owner requires a separate archival/scheduler or terminal-ACK state. No new state or worker is inferred.

### Corrected disposition

The accepted recipient rule for recovery events is no longer an open gap. The previous candidate rows for other event families are not accepted requirements. This register now tracks only implementation/proof boundaries already present in source and the narrowly unresolved terminal reconciliation timing. Core Lite evidence is not production durability or a distributed delivery guarantee. No runtime, schema, API, scheduler, authority, fencing, Android/Windows source/build or CI/workflow changes are made. 047 and 042 remain paused.
