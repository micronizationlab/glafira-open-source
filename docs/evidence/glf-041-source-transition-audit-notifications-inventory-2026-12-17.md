# GLAFIRA 041 — Identity source-transition inventory for Audit and Notifications

**Inspection date:** 2026-12-17  
**Inspected main commit:** `bd7daf200e002330a01cc7e43a2689ce13520b82`  
**Inspected source blobs:**
- `identity.py`: `cc8a0aa8062ba3ee124e090cfc0f10815a67dee4`
- `identity_api.py`: `7e71c807c1548b99082595dea16f327cdf989097`
- `database.py`: current main schema
- `bridge_certificates.py`: `977710334b081462e72062942d9fed249e7ef3f4`

**Status:** Evidence inventory only. It does not define the final Audit event catalogue, notification recipients, or production transaction contract.

## 1. Existing IdentityStore event streams

| Local table | Event vocabulary | Source transition(s) | Current properties |
|---|---|---|---|
| `identity_events` | `device_claimed`, `device_approved`, `device_revoked` | Device claim, Owner approval, Owner revocation | Append-only update/delete triggers; Device ID and actor recorded |
| `device_session_events` | `issued`, `renewed`, `revoked` | Device session issue, renewal/token replacement, session logout/revocation and Device revocation | Append-only update/delete triggers; Device ID, session ID and actor recorded |
| `device_operation_grant_events` | `granted`, `revoked` | Owner changes `device:operations:write` grant | Append-only update/delete triggers; grant state is separate from Device identity |
| `device_shared_read_grant_events` | `granted`, `revoked` | Owner changes `device:projects:read` grant | Append-only update/delete triggers; separate grant stream |

These are existing local identity event tables. They are not records in the new `AuditJournal` and do not satisfy the Owner-selected Audit retention, reader/export or legal-hold policy by themselves.

## 2. State transitions with no equivalent AuditJournal/NotificationOutbox call in inspected source

A source scan of `identity.py`, `identity_api.py` and `bridge_certificates.py` found no import or invocation of `AuditJournal` or `NotificationOutbox` at the inspected main commit.

| Source area | Current state change evidence | Audit/outbox integration status |
|---|---|---|
| Owner setup/bootstrap | Owner credential and setup metadata are created | No direct AuditJournal/outbox call found |
| Owner login/handoff | Owner auth session is created/committed/cancelled; client/handoff metadata changes | No direct AuditJournal/outbox call found |
| Owner logout | Owner auth session is revoked | No direct AuditJournal/outbox call found |
| Owner session recovery | Recovery start/challenge/complete and recovery receipt state are managed | No direct AuditJournal/outbox call found |
| Recovery-key rotation | Owner-held recovery key is replaced after fresh Owner authentication | No direct AuditJournal/outbox call found |
| Device claim/approval/revocation | Existing local `identity_events` are written | No AuditJournal/outbox call found alongside the local event write |
| Device grant changes | Existing local grant event rows are written | No AuditJournal/outbox call found alongside the grant change |
| Device session issue/renew/revoke | Existing local session event rows are written | No AuditJournal/outbox call found alongside the local event write |
| Bridge TLS stage/activate/disable/retire | Certificate generation state and active generation are changed through the certificate store and Owner-only routes | No direct AuditJournal/outbox call found in the inspected API/store files |

Absence here means only that no direct call was found in these inspected files. It does not prove that no other higher-level observer exists elsewhere in the repository.

## 3. Separation of the three mechanisms

1. **Identity event tables** record selected local Device/session/grant facts with their own append-only triggers.
2. **AuditJournal** (merged PR #931) is a separate Core Lite append-only audit helper with event class, policy revision, retention deadline, metadata allowlist and legal-hold placement. Its reader/export and failure evidence remain in active PRs.
3. **NotificationOutbox** (active PR #932) is a separate Core Lite obligation helper with event-time recipient snapshots, polling delivery, retry/expiry and separate delivery/ACK states.

No source-transition integration currently joins these three mechanisms. Do not treat a row in an identity event table as proof that an AuditJournal record or notification obligation was created.

## 4. Candidate integration seams — not a final event catalogue

The existing source provides natural seams for later independent implementation tasks:

- Device claim, approval, revocation and grant changes.
- Device session issue, renewal and revocation.
- Owner setup, login/logout, recovery and recovery-key rotation.
- Bridge TLS certificate stage, activate, disable and retire.

For each seam, a future task must specify the event identity, accepted Audit event class/type, metadata allowlist, policy revision, recipient snapshot, expiry and failure/no-success-receipt behavior. This memo does not choose those values or infer that every transition must notify every trusted Device.

## 5. Local transaction observations and limits

- Several IdentityStore state transitions use a local SQLite connection and `BEGIN IMMEDIATE`; for example, Device approval, grant changes, Device session renewal and Device revocation.
- The current Device revocation path locally updates Device status, active Device sessions and active grants, and appends their local event rows within its SQLite transaction.
- This is Core Lite implementation evidence only. It is not production authority, durable outbox coupling, multi-instance fencing, crash reconciliation or a production transaction guarantee.
- A later Core Lite integration task may test caller-owned transaction behavior, but must not generalize that result to production.

## 6. Required next evidence before source-transition integration

1. Complete and merge the active Audit writer failure tests (#937), Audit access/export (#944) and Notifications outbox (#932) only after required checks pass.
2. Reconcile the exact event catalogue and recipient rules with the Owner-approved policy packets; no recipient mapping is inferred here.
3. Create separate independent integration tasks by transition family, so Audit and Notification obligations are written through the existing local caller-owned transaction without silently changing the production authority contract.
4. Add failure injection for each source transition: Audit append failure, outbox insert failure, duplicate event/replay, lost poll response, stale policy/session, and no-success-receipt/no-effect behavior as applicable.
5. Keep Device key rotation blocked until its authority/persistence/commit-boundary contract is resolved. Do not implement a generic step-up runtime until the per-action proof contract is accepted.

## 7. Non-claims and project boundaries

- SQLite remains a Core Lite dev/test candidate only.
- No production audit durability, source-transition atomicity, authority epoch, fencing, multi-instance or database choice is made.
- No final Audit event catalogue, notification recipient set or event-to-message mapping is accepted by this inventory.
- No runtime, schema, API, migration, dependency or build changes are made.
- Android/Windows builds and protected paths remain untouched; the Android Ed25519 anomaly remains untouched.
- PR #899 remains Draft. 047 and 042 remain paused.
