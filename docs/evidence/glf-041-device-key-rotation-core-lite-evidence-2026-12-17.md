# GLAFIRA 041 — Core Lite Device key-rotation source evidence

**Inspection date:** 2026-12-17
**Inspected main commit:** `298978b5b669786600d7647cbb53764d61ea915f`
**Source files:**
- `apps/mother-core/src/glafira_core/database.py` — blob `abca9650653d077d3ac95ec04d8925f15c5332c6`
- `apps/mother-core/src/glafira_core/identity.py` — blob `cc8a0aa8062ba3ee124e090cfc0f10815a67dee4`

**Status:** Evidence only. No Device key-rotation implementation is present or authorized by this memo.

## 1. Current identity records

### `trusted_devices`

The current Core Lite schema defines:

- `device_id` as the primary key;
- `public_key` and unique `key_fingerprint`;
- `status` constrained to `pending`, `trusted` or `revoked`;
- creation, approval, revocation and last-seen timestamps.

This supports a stable Device ID and one currently stored public key/fingerprint. The inspected schema does not contain a second/pending key, a rotation request ID, a transition deadline, a dual-proof record or a key-rotation state.

### Device sessions and proof challenges

- `device_sessions` references the stable Device ID and stores token hash, scopes, creation/expiry, revocation and optional replacement-session ID.
- `device_auth_challenges` currently constrains `purpose` to `issue` or `renew`; it is not a public-key rotation challenge.
- Session renewal verifies fresh proof under the Device's current key and creates/replaces a session token. That is session-token renewal, not public-key rotation.

### Device grants

The current Core Lite schema has separate `device_operation_grants` and `device_shared_read_grants` tables, each keyed by Device ID with grant/revocation timestamps. Their schema does not encode a criticality classification or a required reapproval marker for key rotation.

## 2. Existing transaction evidence

### Approval

`IdentityStore.approve_device` opens a database connection, starts `BEGIN IMMEDIATE`, checks the active Owner session, updates a pending Device to trusted, and appends a `device_approved` identity event on that same local connection.

### Session renewal

`IdentityStore.renew_device_session` uses a local write transaction to validate the current Device session and fresh key proof, replace the token/session record and update Device activity metadata. This operation does not change `trusted_devices.public_key` or `key_fingerprint`.

### Device revocation

`IdentityStore.revoke_device` starts `BEGIN IMMEDIATE`, validates the Owner session and the existing one-use `device.revoke` proof, consumes that proof, marks the Device revoked, revokes active Device sessions, writes session-revocation events and revokes active operation/shared-read grants with their event records.

This is evidence of one Core Lite SQLite transaction path for revocation. It is not evidence of production authority, multi-instance fencing, crash reconciliation or a production commit boundary.

## 3. Rotation policy compared with current source

| Owner-approved requirement | Current source evidence | Status |
|---|---|---|
| Preserve stable Device ID | `trusted_devices.device_id` is the stable primary key referenced by sessions and grants | Existing data model supports the identity anchor; no rotation behavior |
| Require old-key and new-key proof | Current challenge purpose supports only issue/renew; no dual-key rotation proof path found | NOT IMPLEMENTED |
| 24-hour transition window | No rotation state or transition deadline field found | NOT IMPLEMENTED |
| Revoke sessions at successful rotation commit | Revocation path can revoke all Device sessions locally; no rotation commit path invokes it | NOT IMPLEMENTED |
| Preserve permissions; critical grants require reapproval | Grants are separate and current schema has no criticality/reapproval marker | CLASSIFICATION AND ROTATION HANDLING OPEN |
| Lost/compromised old key fails closed | No key-rotation or recovery-bypass path found in the inspected source | No bypass observed; dedicated fail-closed proof still required |

## 4. Required evidence before an implementation task

The following remain genuine prerequisites, not choices to infer from the current SQLite code:

1. **Transition operation allowlist:** define exactly what old and proposed new keys may do during the 24-hour window. Until accepted, deny unlisted operations.
2. **Critical permission catalogue:** explicitly classify the existing grant types and any future permission scopes; do not infer criticality from names.
3. **Authority and commit boundary:** identify the authoritative component and how rotation, revocation, recovery, session invalidation, grant reapproval, audit and notification obligations obtain one unambiguous commit outcome.
4. **Concurrency and uncertain commit:** specify duplicate request identity, concurrent rotate/revoke/recovery behavior, restart reconciliation and stale-writer rejection.
5. **Lost/compromised old key:** keep the path fail-closed; no new-key-only substitution, revoke-and-re-enroll shortcut or recovery bypass is supported by current Owner decisions.

PR #930 already records the broader authority/persistence gate. This memo does not replace it or resolve it.

## 5. Explicit non-claims and boundaries

- SQLite is a Core Lite dev/test candidate only.
- No production database, PostgreSQL, authority epoch, fencing, lease, multi-instance coordination or production transaction guarantee is selected.
- No key-rotation schema, endpoint, runtime, migration or tests are implemented here.
- No Android/Windows source or build is touched.
- The Android Ed25519 compatibility anomaly remains untouched.
- PR #899 remains Draft; 047 and 042 remain paused.

**Conclusion:** current source provides useful local building blocks (stable Device identity, current-key proof, session revocation and grant revocation), but no public-key rotation lifecycle. The missing operation allowlist and authority/persistence/commit contract are real blockers; this memo does not pretend otherwise.

## 6. Current-source reconciliation — 2026-12-17

**Current inspected main:** `c843e03f292f15d522c9bebfc1c360e9c897f608`. This section supplements the earlier schema/transaction evidence.

- The current `trusted_devices` record still contains one active `public_key` and unique `key_fingerprint`, with stable `device_id`; no pending-key or rotation-state fields are present.
- The current `device_sessions` record includes both its shorter `expires_at` and immutable `absolute_expires_at`, plus token hash, scopes, revocation and replacement-session reference. The seven-day family deadline is carried forward on token renewal.
- `device_auth_challenges.purpose` remains constrained to `issue` and `renew`. A renewal challenge is bound to the existing Device session; it is not a rotation challenge.
- In `IdentityStore.renew_device_session`, the signature is verified against the currently stored Device public key. The path creates a replacement session, carries forward `absolute_expires_at`, consumes the renewal challenge, revokes/replaces the prior session, records a session event and appends AuditJournal evidence. The only update to `trusted_devices` in this path is `last_seen_at`; neither `public_key` nor `key_fingerprint` is replaced.
- `IdentityStore.approve_device` promotes a pending Device to trusted and records identity/Audit evidence; it does not stage or replace a key.
- `IdentityStore.revoke_device` is a terminal revocation path: it consumes the existing action-bound Owner proof, marks the Device revoked, revokes active sessions and active operation-write/shared-read grants, records events, appends AuditJournal evidence and reconciles notification obligations.

### 6.1 Current state against accepted policy

| Owner-approved planned-rotation element | Current-source finding |
|---|---|
| Stable Device ID | Existing primary key and Device references provide the identity anchor |
| Old-key + new-key proof | No rotation-specific dual-proof record or handler |
| 24-hour transition | No rotation start/expiry fields or rotation lifecycle |
| Old key remains active; pending key cannot perform ordinary operations | No pending-key state exists |
| Same-ID key/fingerprint replacement | No rotation commit operation |
| Revoke all Device sessions at key commit | Existing revocation can revoke sessions, but no key-replacement transaction invokes it |
| Preserve noncritical grants; critical grants require Owner reapproval | Separate grant tables exist; no accepted criticality catalogue or rotation reapproval state |
| Unique rotation operation and replay receipt | No rotation operation ID or receipt in current schema/source |

### 6.2 Remaining Owner/architecture gates

1. Explicit old-key-lost and old-key-compromised exception policy. No recovery-key-only or new-key-only bypass is authorized.
2. Exact allowlist of operations available to the old key during the 24-hour window.
3. Versioned critical-permission catalogue, including classification of `device:operations:write` and `device:projects:read`.
4. One commit boundary covering key/fingerprint replacement, all Device session revocation, grant disposition, Audit append and notification obligation.
5. Concurrency, replay, restart, lost-response and Owner-revocation race behavior.
6. Production time authority, rollback resistance and skew handling for the 24-hour transition remain unselected.

The source confirms useful Core Lite primitives but no planned key-rotation lifecycle. No authority epoch, fencing, PostgreSQL, production persistence or production atomicity guarantee is selected. No key-rotation implementation is authorized by this evidence memo.
