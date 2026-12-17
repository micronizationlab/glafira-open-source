# GLAFIRA 041 — Device key rotation implementation gates

**Status:** policy accepted; implementation blocked. This packet does not select production authority or persistence.

## Accepted Owner policy (unchanged)

- Preserve Device ID.
- Confirm transition using old + new key.
- Transition window: 24 hours.
- Revoke sessions at commit.
- Preserve permissions; critical permissions require reapproval.
- Lost/compromised old-key path remains fail-closed; no bypass.

## Source evidence

PR #942 mapped the current trusted Device, session/challenge and grant records and the existing local revocation transaction. It found no public-key rotation state, dual-key proof transition record, 24-hour rotation window or rotation commit operation in the inspected source.

## Required pre-implementation decisions

1. Exact transition operation allowlist: which Device operations remain available during pending rotation and which are blocked.
2. Exact critical-permission classification and reapproval rule.
3. Commit boundary that atomically changes the active key, revokes sessions and preserves/reapproves grants.
4. Authority and persistence semantics for concurrent/replayed rotation requests.
5. Recovery path for a lost/compromised old key; current Owner policy requires fail-closed behavior and does not authorize a bypass.

## Explicit non-decisions

No PostgreSQL, production database, authority epoch, fencing, multi-instance lock or commit protocol is selected. SQLite remains Core Lite candidate only. No runtime implementation begins in this packet.

**Disposition:** implementation blocked pending the exact transition allowlist and authority/persistence/commit-boundary contract.


## Current-source reconciliation — after PR #1015

PR #1015 is merged and provides the current Core Lite source evidence:

- `trusted_devices` stores one active public key and unique key fingerprint under the stable Device ID. No pending key, rotation operation ID, transition timestamp, dual-proof record or rotation state exists.
- `device_auth_challenges` supports only `issue` and `renew`; there is no key-rotation challenge purpose.
- Device session renewal verifies the presented proof using the currently stored public key, creates a replacement session and carries forward the existing seven-day `absolute_expires_at`. It updates only Device `last_seen_at`; it does not replace the long-term public key or fingerprint.
- Existing operation-write and shared-read grants are separate records without a criticality or rotation reapproval marker.
- Existing Device revocation consumes the narrow Owner `device.revoke` proof and revokes Device status, sessions and grants. It is terminal revocation, not identity-preserving key rotation.

### Implementation readiness verdict

**NOT IMPLEMENTATION-READY.** The planned-rotation policy is accepted, but the runtime state machine cannot be implemented safely until the Owner resolves the old-key-lost/compromised exception and exact operation allowlist, and the architecture separately defines the authority/persistence/commit boundary. Critical permission classification must be accepted before grant disposition is coded. No new key, schema, route, endpoint or commit algorithm is inferred here.

The seven-day session-family expiry and the 24-hour key-rotation transition are separate deadlines. The former is implemented for Core Lite sessions; the latter has no runtime state or expiry enforcement yet. Production time authority, rollback policy and fencing remain unselected.
