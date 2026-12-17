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
