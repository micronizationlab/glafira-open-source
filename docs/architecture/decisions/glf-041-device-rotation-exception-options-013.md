# GLAFIRA 041 — Device rotation lost/compromised old-key exception options

**Snapshot:** 2026-12-17  
**Issue:** #1101  
**Decision state:** OWNER_DECISION_REQUIRED. No exception option is selected.  
**Implementation state:** NOT_AUTHORIZED.

## Accepted planned-rotation policy remains unchanged

- Preserve stable Device ID.
- Require proof from the currently trusted old key and proposed new key.
- Use a 24-hour transition window. Old key remains active until commit; pending new key cannot authenticate ordinary Device operations.
- At commit, replace the public key/fingerprint for that Device ID and revoke every Device session.
- Preserve eligible permissions; critical permissions remain ineffective until explicit Owner reapproval.
- Bind transition to unique operation ID and Device ID; replay resolves to the same transition.
- Failure or expiry before commit leaves the old key active and does not partially transfer grants.

The unresolved question applies only when the old key is lost, inaccessible or suspected compromised.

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

## Safe interim behavior

Until the Owner selects an exception policy:
- A lost, inaccessible or suspected compromised old key cannot use planned rotation.
- Do not bypass old-key proof with email, support intervention, recovery-key possession alone or a newly claimed key.
- Keep the Device blocked from privileged operations when key trust is uncertain.
- Use existing Device revocation only when its current authorization contract can be satisfied.
- Do not transfer permissions, preserve Device ID through an undocumented alias, or mint replacement sessions.
- No implementation may begin until the exception choice and production authority/persistence boundary are separately resolved.

## Owner decision requested

Which disposition should govern a Device whose old private key is lost, inaccessible or suspected compromised?

- A: strict fail-closed; revoke the old Device and enroll a new Device ID with no automatic grant transfer.
- B: Owner-authorized continuity recovery; preserve Device ID only after a newly accepted high-assurance Owner recovery ceremony and new-key proof.
- C: introduce a separately provisioned offline recovery credential, with its own lifecycle and one-time use.
- D: no exception path; all such Devices remain blocked until a later explicit policy decision.

No selection is made in this packet. Planned old-key/new-key rotation remains accepted and unchanged. Production database, persistence, authority epoch, fencing and multi-instance semantics remain unselected.
