# GLAFIRA 041 — notification revocation and terminal-state reconciliation

## Accepted behavior already implemented

- Recipient Device IDs are snapshotted at event time.
- Delivery and acknowledgement statuses are separate.
- Polling is Mother Core only.
- Retry uses full jitter, capped at six hours.
- Obligation expiry is fixed at seven days.
- Revoked Devices cannot poll or ACK; obligations are not redirected to replacement Devices.

## Current Core Lite status vocabulary

The merged outbox uses delivery states including `pending`, `delivered`, `expired` and `revoked`, while acknowledgement remains independently `pending` or `acknowledged`. A revoked delivered-but-unacknowledged obligation therefore remains acknowledgement-pending while its delivery state is revoked; it is not silently acknowledged or transferred.

## Remaining reconciliation question

PR #956 records that only the terminal vocabulary and reconciliation timing for revocation remain open. The implementation currently marks obligations revoked on Device revocation and prevents further polling/ACK. This packet does not invent a new terminal ACK status or a background reconciliation schedule.

## Candidate test assertions

1. Revocation before first poll prevents delivery to the revoked Device.
2. Revocation after delivery changes delivery state to revoked, leaves acknowledgement pending, and prevents ACK.
3. Replacement Device does not inherit the old obligation.
4. Expiry remains seven days from event creation, independent of delivery/revocation.
5. Repeated revocation is idempotent and does not rewrite the event-time recipient snapshot.

**Disposition:** observed Core Lite behavior documented; terminal reconciliation timing remains an explicit Owner decision if a new state or scheduler is required.
