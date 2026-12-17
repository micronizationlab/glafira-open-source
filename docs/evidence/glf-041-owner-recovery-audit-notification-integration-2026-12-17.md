# GLAFIRA 041 — Owner recovery Audit and notification integration contract

**Date:** 2026-12-17. Core Lite implementation contract only; no production authority or persistence decision.

## 1. Governing Owner decisions

- Owner Audit policy explicitly includes recovery in the AUTHORITY retention class (seven years).
- Security-critical transitions fail closed if the required Audit record cannot be committed; no state transition or success receipt may claim success without it.
- Owner Notifications requires active trusted Devices to be snapshotted at each recovery source event's commit boundary.
- Polling is Mother Core only; the exact snapshotted Device must authenticate to poll/ack; revoked Devices cannot retrieve or acknowledge; no redirection to replacement Device identities.
- Notification expiry is seven days, full-jitter exponential backoff with six-hour ceiling, and delivery/ACK statuses are separate.

## 2. Source transition boundaries observed

### Recovery start

`IdentityStore.start_owner_recovery` acquires a SQLite writer transaction, validates the Owner-held recovery key verifier, creates or resumes the pending recovery marker and challenge state, and returns the recovery status only after the connection context completes.

A new start event occurs only when no pending recovery marker existed for this recovery identity. Resuming the same pending recovery, including after process-epoch reset, is not a new source event and must not create a second obligation. A stable event identity is derived from the stored opaque recovery ID hash, not the raw recovery ID.

### Recovery completion

`IdentityStore.complete_owner_recovery` acquires a SQLite writer transaction for the final commit, revalidates pending recovery and trusted-device proof, changes the Owner credential, revokes existing Owner and Device sessions, removes pending recovery/challenge state, and stores a committed recovery receipt.

The successful completion event is emitted once in this same transaction. A retry after the committed receipt exists returns the receipt and must not create another Audit event or notification obligation.

## 3. Required same-transaction writes

For each first recovery-start event and successful recovery-completion event:

1. Apply the source recovery state transition.
2. Append one AuditJournal record with event class AUTHORITY and the corresponding closed event type.
3. Snapshot trusted active Devices into NotificationOutbox using the same source event ID.
4. Persist the source idempotency/receipt state.
5. Commit once.

Recommended stable event IDs:
- `owner-recovery-start:{recovery_id_hash}`
- `owner-recovery-complete:{recovery_id_hash}`

The notification `source_event_id` must equal the corresponding Audit event ID, so every obligation points to the authoritative event. `NotificationOutbox.snapshot` already enforces event-time trusted-Device snapshot and idempotency.

If Audit append or outbox snapshot fails, the caller-owned SQLite transaction must roll back the pending/completed source state and all partial records. No success response or committed receipt may escape. This is a Core Lite transaction test only, not a production durability guarantee.

## 4. Safe metadata and message

Allowed bounded Audit metadata may include:
- actor_type: a closed value such as `OWNER_RECOVERY`;
- action: `owner.recovery.start` or `owner.recovery.complete`;
- outcome: `pending` or `committed`;
- correlation_ref: the opaque recovery ID hash.

Do not store raw recovery ID, recovery key, password, verifier, challenge ID/nonce, signature, proof, bearer token, private key, or session token.

Notification body must use an approved generic template only. The current outbox safe-message allowlist includes `A security event needs review`, which avoids disclosing recovery details. No free-form content or secret metadata is allowed.

## 5. Required tests

- First start writes exactly one AUTHORITY audit event and snapshots exactly the trusted active Devices at that transaction boundary.
- Repeated start for the same pending recovery and process-epoch reset do not duplicate the start event or recipient snapshot.
- Completion writes exactly one AUTHORITY event and one event-time recipient snapshot.
- Retry after committed completion returns the stored receipt without duplicate event/obligations.
- Inject Audit append failure at start and completion; source state, Audit and outbox writes all roll back.
- Inject outbox recipient INSERT failure after its snapshot marker; source state, Audit, snapshot marker and partial obligations all roll back.
- A revoked Device cannot poll or acknowledge; a replacement Device receives no redirected obligation.
- No response contains raw recovery identifiers, keys, proofs or tokens.

## 6. Boundaries

No generic step-up proof contract is inferred. Device key rotation, TLS pin values, production authority/fencing, production persistence and clock authority remain separate gates. SQLite remains a Core Lite dev/test candidate only. PR #899 remains Draft; 047 and 042 remain paused.
