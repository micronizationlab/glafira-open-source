# GLAFIRA 041 — Device rotation lost/compromised old-key exception options

**Snapshot:** 2026-12-18
**Issue:** #1101
**Decision state:** OWNER_DECISION_ACCEPTED — OPTION A (2026-12-18).
**Implementation state:** POLICY_ACCEPTED; no new recovery API, schema, credential, persistence or authority mechanism is authorized.

## Accepted planned-rotation policy remains unchanged

- Preserve stable Device ID.
- Require proof from the currently trusted old key and proposed new key.
- Use a 24-hour transition window. Old key remains active until commit; pending new key cannot authenticate ordinary Device operations.
- At commit, replace the public key/fingerprint for that Device ID and revoke every Device session.
- Preserve eligible permissions; critical permissions remain ineffective until explicit Owner reapproval.
- Bind transition to unique operation ID and Device ID; replay resolves to the same transition.
- Failure or expiry before commit leaves the old key active and does not partially transfer grants.

The unresolved question applies only when the old key is lost, inaccessible or suspected compromised.

## Owner decision — Option A accepted (2026-12-18)

The Owner selected **Option A: strict fail-closed and new Device enrollment** in Issue #1101 on 2026-12-18.

Accepted behavior:
- If the old private key is lost, inaccessible or suspected compromised, abort planned rotation. Old-key proof is never bypassed.
- The Owner may revoke the existing Device only through the existing Device revoke proof contract, unchanged: fresh Owner password, one-time proof, bound to the Owner session, revoke action and exact Device ID, with a 60-second TTL.
- After successful revoke, the Owner uses the existing pairing and Owner-approval flow to enroll a new Device identity with a new Device ID.
- No stable-ID continuity, undocumented alias, automatic session transfer or automatic permission transfer.
- All old Device sessions remain revoked. The new Device starts without inherited sessions.
- New grants are issued under existing Owner controls; critical grants require explicit Owner approval under the existing permission catalogue.
- Revoke and new enrollment are separate lifecycle events. Do not add audit fields, correlation identifiers or secret material; use only existing non-secret references where already supported.

This is a policy-level selection using existing contracts. It does not authorize a new recovery API, schema, credential, persistence mechanism, database choice, authority epoch, fencing rule or multi-instance design. Options B, C and D are not selected. Planned old-key/new-key rotation remains unchanged.

## Option A — strict fail-closed and new Device enrollment

Abort rotation when old-key proof is unavailable. The Owner may revoke the existing Device under the current revoke contract, then enroll and approve a new Device identity.

- Proof: existing Device revoke proof only — fresh Owner password, one-time, bound to Owner session, revoke action and exact Device ID, 60-second TTL. New enrollment uses the existing pairing and Owner approval contract.
- Device ID: new enrollment receives a new ID; no silent continuity or aliasing.
- Sessions: revoke all old Device sessions; new Device starts without inherited sessions.
- Permissions: no automatic transfer. Grants are issued to the new Device under existing Owner controls; critical grants require explicit approval.
- Audit/notifications: record revoke and new enrollment as separate lifecycle events, linked only by a non-secret reference if the accepted contract permits.
- Replay/concurrency: existing revoke idempotency applies; enrollment is a separate operation. No partial grant transfer.
- Security: strongest fail-closed boundary and smallest new attack surface.
- Cost: loss of stable Device identity and manual re-enrollment; if Owner cannot complete revoke, access remains blocked.

## Option B — Owner-authorized continuity recovery

Permit replacement without old-key proof only after a separately defined high-assurance Owner recovery ceremony and independent proof from the new key. Preserve the stable Device ID only after that ceremony succeeds.

- Proof: the existing Owner recovery ceremony is a possible base, but its current purpose is Owner recovery. Reusing it for Device replacement is a new authorization. Exact factors, freshness, TTL, target binding and anti-replay envelope remain unresolved.
- Device ID: stable ID retained only after the Owner recovery decision commits.
- Sessions: revoke all Device sessions atomically with key replacement.
- Permissions: non-critical grants may be preserved only if the Owner accepts the continuity risk; critical grants remain disabled until Owner reapproval.
- Audit/notifications: record exception reason and recovery ceremony reference without storing secrets; notify Owner through the accepted notification contract.
- Replay/concurrency: one exception operation ID; competing attempts cannot produce two active keys. Commit binds key replacement, session revocation and grant disposition.
- Security: preserves identity but creates a path to replace a Device credential without old-key possession. Compromise of Owner recovery becomes a Device-takeover risk.
- Cost: requires a robust Owner recovery path and separately tested exception lifecycle.

## Option C — separately provisioned offline recovery credential

A high-entropy offline Owner-controlled recovery credential authorizes replacement when the old key is unavailable, together with new-key proof and explicit Owner confirmation.

- Proof: new offline recovery credential plus new-key proof. This credential is not part of the accepted rotation contract. Generation, custody, storage, backup, rotation, revocation, rate limit, recovery and destruction rules must be designed first.
- Device ID: stable ID can be retained after successful offline recovery.
- Sessions: revoke all Device sessions at commit.
- Permissions: critical grants require Owner reapproval.
- Audit/notifications: record use without logging the credential; notify Owner after recovery and on failed attempts.
- Replay/concurrency: credential use is one-time and atomically consumed with key replacement and session revocation.
- Security: avoids dependence on old Device key but creates a new high-value recovery secret; theft or loss becomes a separate system risk.
- Cost: requires secure offline issuance, custody, backup and replacement procedures.

## Comparison

| Criterion | A — fail-closed/new identity | B — Owner continuity recovery | C — offline credential |
|---|---|---|---|
| Old-key proof | Required for planned rotation; absent means abort | Exception bypasses old-key proof after Owner recovery | Exception bypasses old-key proof after offline credential |
| Stable Device ID | No; new enrollment | Yes, after accepted ceremony | Yes, after accepted ceremony |
| New-key proof | Required for new enrollment | Required | Required |
| Session handling | Revoke old Device sessions; new Device starts fresh | Revoke all sessions atomically at commit | Revoke all sessions atomically at commit |
| Permission transfer | None | Only if accepted; critical grants reapproved | Critical grants reapproved |
| New high-value secret | None | Owner recovery path gains a new purpose | Yes, offline credential |
| New attack surface | Lowest | Owner recovery takeover | Offline credential theft/loss |
| Implementation scope | Existing revoke plus normal enrollment | New exception state machine and proof binding | New secret lifecycle plus exception state machine |

## Accepted lost-old-key behavior

- A lost, inaccessible or suspected compromised old key cannot use planned rotation; abort when old-key proof is unavailable.
- Do not bypass old-key proof with email, support intervention, recovery-key possession alone or a newly claimed key.
- Keep the Device blocked from privileged operations when key trust is uncertain.
- Use existing Device revocation only when its unchanged authorization contract can be satisfied: fresh Owner password, one-time, Owner-session/action/exact-Device binding, 60-second TTL.
- After revoke, use normal pairing and Owner approval to create a new Device ID.
- Do not transfer old sessions, permissions or identity through aliases. Critical grants require explicit Owner approval.
- No new recovery API, schema, credential, persistence or authority mechanism is introduced.

## Decision status

Option A is accepted by the Owner in Issue #1101 on 2026-12-18. Options B, C and D are not selected. The policy choice is closed; implementation evidence for the existing revoke and enrollment paths remains part of GLAFIRA 041. Planned old-key/new-key rotation remains accepted and unchanged. Production database, persistence, authority epoch, fencing and multi-instance semantics remain unselected.
