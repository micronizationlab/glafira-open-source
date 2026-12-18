# GLAFIRA 041 — planned Device public-key rotation contract v0.2

**Status:** Owner decisions recorded 2026-12-18.
**Scope:** Planned same-identity rotation in Core Lite. This is not a lost-key recovery path and does not select production authority or persistence.

## 1. Owner decisions

- Planned rotation has a 24-hour transition window.
- The eligible set is the allowlist of existing trusted Devices only.
- The stable Device ID is preserved; rotation does not create a replacement Device identity.
- The old public key remains the active verification key until the new public key has been durably fixed at the commit boundary.
- Commit occurs only after the new key is recorded and validated.
- The old key is retired and all sessions issued under the prior key are revoked at commit.
- Unknown/future grant scopes fail closed.

## 2. Start and staging

1. Require a valid Owner session and R2 Step-up bound to the exact stable Device ID and rotation operation.
2. Require the Device to be in the existing trusted-device allowlist and not revoked.
3. Require proof of possession from the currently registered old key and proof of possession from the proposed new key. Both proofs bind the same Device ID, transition ID, challenge and new-key fingerprint.
4. Create one pending transition with an immutable transition ID, old/new public-key fingerprints, start time and deadline (start + 24 hours). Store no private key and no reusable raw proof.
5. Keep the old key active. A staged key cannot authenticate ordinary Device sessions, renewals, operations or grants before commit.
6. A second distinct pending transition for the same Device conflicts; retry with the same transition ID is idempotent.

## 3. Commit boundary

The commit is one Core Lite transaction and occurs only after the new key has been fixed in the trusted Device record:

1. Revalidate the pending transition, 24-hour window, active trusted Device, exact old-key fingerprint, new-key proof, Owner session, R2 proof and current policy revision.
2. Persist the new public key and its fingerprint for the same stable Device ID.
3. Only after the new key record is fixed, revoke every session bound to the old key and append the corresponding session/audit events.
4. Preserve device:projects:read only if its existing grant is still live, unexpired and valid under the current policy revision.
5. Treat device:operations:write as CRITICAL: it does not transfer automatically and requires exact Owner reapproval after rotation.
6. Reject unknown or future grant scopes; never widen or synthesize a grant.
7. Commit the transition result and bounded audit event atomically. No success receipt is returned if any required write fails.

If the new key cannot be fixed, the old key remains active and the transition remains pending or is explicitly aborted; no partial session revocation or grant transfer is allowed.

## 4. Window expiry, cancellation and concurrency

- The transition deadline is exactly 24 hours after the accepted start timestamp.
- At or after expiry, commit is denied. The old key remains active unless separately revoked through the existing Owner revoke flow.
- A pending transition cannot be replaced by a different transition ID.
- An explicit Owner cancellation requires R2 and is audited; cancellation leaves the old key active.
- A repeated commit for an already committed transition returns the stable prior result without rotating again.
- Competing commits serialize in the Core Lite SQLite harness. This is local harness evidence only, not cross-instance fencing or production atomicity.

## 5. Lost-key Option A remains separate

If the old key is lost, inaccessible or suspected compromised:
- abort planned rotation; never bypass old-key proof;
- revoke the old Device through the existing device.revoke contract;
- re-enroll through normal pairing and Owner approval with a new Device ID;
- transfer no sessions, grants or identity aliases to the new Device.

No recovery-key, email, support action or new-key-only proof substitutes for the old-key proof required by planned same-identity rotation.

## 6. Required tests

- Only allowlisted existing trusted Devices may start rotation.
- Both old-key and new-key proofs are required and bound to one transition.
- Old key remains active throughout staging; new key is not active before commit.
- A second transition ID conflicts; same-ID retry is idempotent.
- Expired transition cannot commit.
- New key is fixed before any old-key session revocation.
- Failure at each commit write rolls back key replacement, session revocation, grant changes, audit and receipt together.
- Old-key sessions are revoked at commit; new-key sessions require fresh proof.
- Read-only grant is preserved only if still live and policy-valid; critical operations grant requires Owner reapproval.
- Unknown/future grants fail closed.
- Lost-key Option A does not transfer grants or sessions.
- No private key, raw proof or secret enters audit/logs.

## 7. Non-claims

This contract does not select PostgreSQL, production persistence, authority epoch, fencing, multi-instance serialization or production transaction guarantees. SQLite is only a Core Lite candidate. No Android or Windows source/build is changed by this specification.
