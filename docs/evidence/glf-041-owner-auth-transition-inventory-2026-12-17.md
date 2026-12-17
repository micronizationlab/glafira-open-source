# GLAFIRA 041 — Owner authentication and recovery transition inventory

**Inspection date:** 2026-12-17. Evidence only; no final event catalogue or policy changes.

| Transition family | State touched | Security significance | Integration gap |
|---|---|---|---|
| Owner bootstrap/setup | Owner credential and setup metadata | Establishes initial Owner authority | No direct AuditJournal/outbox call found |
| Owner login | Owner auth session | Establishes authenticated Owner session | No direct AuditJournal/outbox call found |
| Owner logout/session revoke | Auth session revocation | Ends Owner authority session | No direct AuditJournal/outbox call found |
| Owner session renewal | Session replacement/expiry state | Extends active session within absolute deadline | No direct AuditJournal/outbox call found |
| Recovery start/challenge | Recovery metadata and challenge state | Initiates restricted recovery path | No direct AuditJournal/outbox call found |
| Recovery completion | Owner credential/session/recovery state | Restores Owner control | No direct AuditJournal/outbox call found |
| Recovery-key rotation | Recovery-key verifier and receipt | Changes recovery capability | No direct AuditJournal/outbox call found |
| Owner action proof | One-time action proof | Step-up evidence for scoped operation | No direct AuditJournal/outbox call found |

For each transition, an accepted event contract must settle event class/type, actor representation, allowed metadata, policy revision and whether a notification is required. Never store passwords, recovery keys, verifier values, challenge nonces, proofs, session tokens or secret material in Audit metadata.

The failure contract must specify whether an Audit append failure prevents source commit and whether a success receipt is withheld. If a transition spans multiple stores, document the actual transaction boundary rather than claiming atomicity.

## Non-decisions

No final Audit catalogue, notification recipients, generic step-up tiers/factors/freshness/TTL, or production authority/fencing/persistence is selected. No runtime behavior is changed. PR #899 remains Draft; 047 and 042 remain paused.


## Current-source reconciliation — after PRs #964, #966, #998 and #1005

**Inspected main:** f3547a66bb92cdb864bda7dbb3c52e9e73c52a48.

The earlier table is a pre-integration snapshot. Current Core Lite source now contains these merged Audit integrations:

| Transition | Current event evidence | Boundary |
|---|---|---|
| Owner bootstrap/setup | owner.initialized AUTHORITY event | Same setup transaction; no recovery secret in metadata |
| Successful Owner login/session issue | owner.session.issued SECURITY event | Same transaction as Owner session creation for the standard Owner login path |
| Failed Owner password / active cooldown denial | owner.authentication.failed SECURITY event with bounded reason code | Same transaction as failed-attempt/cooldown state update; Audit append failure rolls back the counter/lock transition |
| Owner logout/session revoke | owner.session.revoked SECURITY event | Same transaction as session revocation |
| Owner recovery start/completion | owner.recovery.started and owner.recovery.completed AUTHORITY events | Same transaction as recovery state; event-time NotificationOutbox snapshot is also recorded for accepted recovery events |
| Desktop login handoff success | owner.desktop_login.committed SECURITY event | Same transaction as handoff commit; this is distinct from the initial staged Desktop login attempt |

### Still-unresolved or intentionally unlogged transitions

- Desktop handoff expiry, generation supersession and explicit cancellation can revoke a staged session or consume validated pending state. PR #998 inventories these paths but does not accept or implement additional Audit event types. Malformed/untrusted requests remain distinct from bounded validated state transitions.
- Owner session renewal/expiry extension has no separate event identified in the inspected current source.
- Recovery-key rotation has a dedicated Owner password/recovery flow; no new generic step-up or event class is inferred by this inventory.
- Owner action-proof issuance remains a separate narrow proof flow. Do not add a generic proof event or expand the existing Device revocation proof without an accepted event/proof contract.
- No notification recipient mapping is added for login failures, logout, Desktop handoff or generic action proofs. Existing Owner recovery notifications remain the only accepted Owner notification source family in this packet.

### Verification and failure boundary

- test_identity_api.py includes same-transaction Audit coverage for failed Owner password attempts, Audit append failure rollback of the attempt counter and cooldown-lock transition.
- Audit append uses the caller-owned SQLite connection. The rollback evidence is local Core Lite transaction evidence only.
- No production audit durability, cross-resource atomicity, backup/restore, authority or fencing guarantee follows.

This inventory does not create a new event catalogue, notification mapping, proof factor, freshness interval, TTL or policy revision. PR #899 remains Draft; 047 and 042 remain paused. No runtime, schema, dependency, API, Android/Windows source/build or CI/workflow change.
