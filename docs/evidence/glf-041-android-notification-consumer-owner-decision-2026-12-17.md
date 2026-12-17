# GLAFIRA 041 — Android notification consumer acceptance gate

**Date:** 2026-12-17
**Status:** Owner choice required before client implementation.
**Scope:** Android Device client only; no 047/042 work.

## 1. Existing server-side contract

The Core Lite server side is already implemented:
- Owner recovery started/completed are the only accepted notification source events.
- NotificationOutbox snapshots trusted Device recipients at source-event time.
- The authenticated polling endpoint is GET /bridge/v1/notifications (also /devices/notifications); it derives the exact Device ID from the active Device session.
- Delivery state is marked only after the HTTP response is sent. Application acknowledgement is a separate POST /bridge/v1/notifications/{obligation_id}/ack.
- The safe message template is generic: “A security event needs review”. No recovery key, proof, token, message body or private Owner content is returned.
- Retry, seven-day expiry, Device-scoped revocation and no-redirection semantics are implemented in Core Lite.

## 2. Current Android client gap

The current Android source tree contains no notification poller, no ACK caller and no notification display consumer. The manifest targets SDK 35 and does not declare POST_NOTIFICATIONS. No Android notification channel or runtime notification-permission flow exists.

This is a client-consumer gap, not a missing server outbox or a reason to add a third-party sync engine.

## 3. Reuse-first platform capability

Android already provides the required native building blocks:
- NotificationManager and NotificationChannel for OS-level display.
- POST_NOTIFICATIONS runtime permission on Android 13/API 33 and later.
- Existing authenticated Bridge session client for the Device bearer token.
- Existing native JobScheduler service and network constraints for background work.

No third-party notification library is required. WorkManager is not required merely to display a notification. The existing JobScheduler/outbox worker should not be modified until a dedicated client task is accepted.

## 4. Owner choice required

### Option A — OS notifications
- Poll through the authenticated Device session when permitted by the background scheduling contract.
- Persist the obligation locally before ACK; deduplicate by obligation ID.
- Display only the approved generic message through NotificationManager.
- Request POST_NOTIFICATIONS permission with an explicit explanation; if denied, retain the obligation for in-app review and do not silently claim user-visible notification.
- Use a stable notification tag derived from the opaque obligation ID so retry does not create duplicate visible alerts.

### Option B — in-app inbox only
- Poll while the app is active and persist each obligation in a bounded local inbox.
- Display the generic message in the app without requesting OS notification permission.
- ACK only after the obligation is durably stored locally.
- Background delivery is not promised while the app is inactive.

### Option C — both
- Persist locally, ACK according to the accepted receipt contract, and display in-app plus OS notification when permission is granted.
- Deduplicate both surfaces by the same obligation ID.
- Requires both inbox lifecycle and runtime notification permission handling.

## 5. Acceptance fields that must not be inferred

Before implementation, Owner must select:
1. OS notification, in-app inbox or both.
2. Whether OS permission denial leaves the obligation pending for in-app review.
3. Whether ACK means durable local receipt or successful OS display.
4. Whether notification taps open a generic security-event screen or a specific recovery status view.
5. Whether polling is allowed in background or only while app is active.

No option changes server recipient policy, safe-message content, delivery/ACK separation, retry/expiry, or the Owner recovery protocol.

## 6. Implementation boundary after acceptance

A future single-task PR may add the Android poll/ACK consumer, local inbox/deduplication and the selected display surface. It must preserve:
- exact authenticated Device binding and no caller-supplied Device identity;
- no ACK before durable local receipt (unless Owner explicitly accepts a different rule);
- no secrets or recovery material in notifications;
- no redirection after Device revocation;
- retry-safe deduplication by obligation ID;
- permission-denied and offline behavior;
- tests for duplicate poll, lost response, crash before/after local commit, ACK failure, revoked Device and notification permission denial.

This packet does not authorize Android source, manifest, schema or build changes. It records the one user-facing choice needed before the client path can be implemented.
