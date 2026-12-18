# GLAFIRA 041 — Device grant classification evidence 1128

**Issue:** #1128
**Status:** SOURCE INVENTORY VERIFIED; OWNER CLASSIFICATION ACCEPTED BY MERGE OF PR #1128
**Owner acceptance:** PR #1128 merged by `micronizationlab` on 2026-12-18T01:40:26Z; merge commit `2f71251b00a07b9a80cfd2310460ec807bde09e1`.
**Scope:** Documentation only; no runtime or schema changes.

## 1. Exact current Device session scope inventory

Source inspection of `apps/mother-core/src/glafira_core/identity.py` and `identity_api.py` establishes the current allowlist:

| Scope | Source behavior | Owner-managed grant? | Owner-accepted rotation class |
|---|---|---|---|
| `device:session:self` | Default Device session scope; included without an additional Owner grant | No — baseline self-session scope | BASELINE; not a transferable Owner grant |
| `device:operations:write` | Added only when `device_operation_grants` has a live grant; required by Device operation submission | Yes | CRITICAL — explicit Owner reapproval after planned same-identity rotation |
| `device:projects:read` | Added only when `device_shared_read_grants` has a live grant | Yes | NON-CRITICAL read-only — may be preserved through planned same-identity rotation if still live and policy revision is current |

The allowlist is defined by `_DEVICE_SESSION_DEFAULT_SCOPES` and `_DEVICE_SESSION_ALLOWED_SCOPES`. The current optional scope allowlist contains only the two Owner-managed grants above. Unknown scope strings are rejected by the existing session validation path.

## 2. Source evidence

- `identity.py`: default scope `device:session:self`; allowlist includes `device:operations:write` and `device:projects:read`.
- `identity.py`: session issuance derives the two optional scopes from live rows in `device_operation_grants` and `device_shared_read_grants`.
- `identity.py`: session renewal preserves only already-issued scopes whose corresponding live Owner grant remains enabled; clients cannot submit or widen scope lists.
- `identity.py`: `device_session_has_scope_in_connection` rechecks the live grant row for both optional scopes.
- `identity_api.py`: Owner routes `POST /devices/{device_id}/operations-write` and `POST /devices/{device_id}/projects-read` explicitly grant/revoke the two scopes.
- `operation_api.py`: Device operation submission requires `device:operations:write`.

## 3. Owner-accepted classification

1. **CRITICAL — `device:operations:write`.** It authorizes Device-originated operation submission and can cause state-changing work. After planned rotation with both old-key and new-key proofs, do not silently restore this grant; require explicit Owner reapproval for the exact Device ID and exact scope.
2. **NON-CRITICAL — `device:projects:read`.** It is read-only. During planned same-identity rotation, preserve only if the grant remains live, unrevoked, unexpired (where expiry exists), and valid under the current policy revision.
3. **BASELINE — `device:session:self`.** This is the default self-session scope, not an Owner-managed grant. It remains subject to normal Device session authentication, revocation and expiry.
4. **UNKNOWN/FUTURE — fail closed.** Any new scope, grant table or unclassified capability must not be carried across rotation automatically. It requires an explicit classification and Owner decision before adoption.

## 4. Rotation modes remain distinct

### Planned rotation with both proofs available

- Preserve the stable Device ID and the accepted bounded rotation flow.
- Keep old key active until the rotation commit.
- Revoke all Device sessions at commit.
- Preserve only eligible, still-live non-critical grants.
- Require explicit Owner reapproval for `device:operations:write` and any future critical grant.
- Reissue Device sessions under the accepted policy; no stale proof or scope may cross the commit boundary.

### Lost or compromised old key — Owner Option A selected

- Owner decision: Option A was explicitly selected by the Owner on 2026-12-18 for the lost-key recovery case.
- Abort rotation and revoke the existing Device.
- Re-enroll as a new Device ID.
- Transfer **no grants automatically**, including read-only grants.
- The Owner establishes any required grants for the new identity through the existing explicit approval routes.
- Existing `device.revoke` proof semantics remain unchanged.

## 5. Decision and non-decisions

- The classification above is Owner-accepted by the merge of PR #1128 on 2026-12-18.
- No new grant ID, API, schema, table, migration or runtime state machine is introduced.
- No production persistence, database, authority, epoch, fencing or multi-instance semantics are selected.
- Lost-key Option A is separately accepted and documented in PR #1142; it enrolls a new Device ID and transfers no grants automatically.
- GLAFIRA 041 remains INCOMPLETE until runtime proof for the accepted rotation/revocation/enrollment behavior and other independent gates are resolved.
