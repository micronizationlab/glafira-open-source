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


## Current-source reconciliation — 2026-12-17

**Inspected main:** `aa5d172ffd137b4ced459c130a7efa2ef0936cf2`.

`NotificationOutbox.mark_revoked` updates only rows matching the exact Device ID where delivery status is `pending` or `delivered` and acknowledgement status is still `pending`. It changes delivery status to `revoked`; it does not change acknowledgement status, rewrite event-time recipient identity or extend/shorten the fixed expiry. Already acknowledged obligations are left untouched.

The authenticated poll path checks that the exact Device remains trusted before returning obligations. ACK is bound to the exact Device ID and obligation ID. The Device revocation transaction invokes the outbox revocation transition on the same caller-owned SQLite connection. A different/new Device ID does not inherit the prior recipient snapshot.

### Test evidence already present

- `test_revoked_device_cannot_poll_or_acknowledge`
- `test_revocation_marks_delivered_unacknowledged_obligation_revoked`
- `test_revocation_does_not_reopen_or_rewrite_acknowledged_obligation`
- `test_revocation_is_scoped_to_exact_snapshotted_device`
- `test_event_time_snapshot_does_not_backfill_later_trusted_devices`

### Exact remaining boundary

There is no background reconciliation scheduler or new terminal acknowledgement status in the inspected implementation. Expiry is enforced during polling using the persisted fixed deadline. If the Owner wants a separate terminal reconciliation schedule, archival state or ACK-terminal state after revocation, that is a new policy decision and separate implementation task. Do not invent it here.

Core Lite only; no production delivery guarantee, cross-instance scheduler, database, authority, fencing or retention choice is made. No runtime, schema, API, Android/Windows source/build or CI/workflow change.
