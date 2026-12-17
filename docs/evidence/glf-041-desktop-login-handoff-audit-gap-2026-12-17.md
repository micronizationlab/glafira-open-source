# GLAFIRA 041 — Owner Desktop login handoff Audit gap inventory

**Date:** 2026-12-17
**Scope:** Static source evidence only. No new Audit event catalogue or runtime change is accepted here.

## 1. Existing success evidence

`IdentityStore.commit_login` successfully commits a Desktop handoff by updating the Owner session expiry, removing the pending handoff record, storing a short-lived committed receipt and appending `owner.desktop_login.committed` as a SECURITY Audit event in the same Core Lite SQLite transaction.

## 2. Failure-path inventory

| Path in `commit_login` | Current behavior | State mutation? | Audit event in this method? |
|---|---|---:|---:|
| Missing/empty token, invalid client ID, invalid request ID | Returns false before transaction | No | No |
| No pending and no committed receipt | Returns false | No | No |
| Malformed committed receipt JSON | Deletes malformed receipt | Yes, metadata cleanup | No |
| Committed receipt client/token mismatch | Returns false; preserves receipt for legitimate retry | No | No |
| Expired committed receipt | Deletes expired receipt | Yes, metadata cleanup | No |
| Malformed pending receipt JSON | Returns false | No | No |
| Pending receipt client/token/generation/expiry mismatch | Returns false | No | No |
| Pending receipt expired | Revokes the staged Owner session and deletes pending receipt | Yes, security state | No |
| Pending generation superseded | Revokes the staged Owner session and deletes pending receipt | Yes, security state | No |
| Staged Owner session absent/expired/revoked | Deletes pending receipt | Yes, metadata cleanup | No |
| Successful handoff | Extends idle expiry, consumes pending receipt, writes committed receipt | Yes | Yes — `owner.desktop_login.committed` |

`cancel_login` is a separate explicit cancellation path. It consumes pending handoff state and may revoke the staged session; it currently does not append a dedicated Audit event in the inspected method.

## 3. Audit design distinction

1. **Untrusted malformed or unauthenticated requests:** invalid token/client/request syntax, no matching pending record, or mismatched credentials. Automatically creating one Audit row for every arbitrary invalid request could turn an unauthenticated endpoint into attacker-controlled storage growth. This memo does not recommend such logging.
2. **Validated handoff state transitions:** expiration, generation supersession and cleanup that revoke an issued Owner session or consume validated pending state. These are bounded state changes and are stronger candidates for a same-transaction SECURITY Audit record.

## 4. Candidate event evidence — not accepted policy

Potential event vocabulary for a later Owner-reviewed task:

- `owner.desktop_login.handoff_expired`
- `owner.desktop_login.handoff_superseded`
- `owner.desktop_login.handoff_cancelled`

Potential fixed reason codes: `handoff_expired`, `generation_superseded`, `owner_cancelled`, `staged_session_missing`.

Candidate metadata should remain limited to approved Audit fields: `actor_type`, `action`, `outcome`, `reason_code`, and a bounded opaque correlation reference. Do not include token, client ID, raw request ID, password, IP address, exception text or serialized handoff receipt. If correlation is required, use a deterministic one-way digest rather than raw client-supplied identifiers.

This document does not decide which paths must be audited, the final event type names, whether cleanup-only mutations qualify, or the correlation scheme. The final event catalogue remains subject to the accepted Owner policy and review.

## 5. Required implementation proof if selected later

- Audit append and validated session revocation/receipt cleanup share the same Core Lite caller-owned transaction.
- Audit append failure rolls back the associated state mutation and no successful handoff/cancellation receipt is returned.
- Malformed unauthenticated requests do not create unbounded Audit rows.
- Repeated expiry/supersession/cancellation requests are idempotent and do not duplicate terminal effects.
- Existing successful Desktop handoff and 60-second committed receipt retry behavior remain unchanged.

## 6. Boundaries

- No runtime, schema, API, test, dependency or build changes.
- SQLite evidence remains Core Lite-only; no production durability/authority/fencing claim.
- No generic step-up or Device key-rotation decision is made.
- Android/Windows builds, protected paths and Android Ed25519 anomaly remain untouched.
- PR #899 remains Draft; 047 and 042 remain paused.
