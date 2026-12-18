# GLAFIRA 041 — Device public-key rotation owner decision packet

**Decision dates:** planned rotation — 2026-12-17; lost-old-key exception — 2026-12-18
**Owner decisions:** (1) ACCEPTED — preserve Device ID; require old-key and new-key proof; 24-hour transition; revoke sessions at commit; preserve eligible permissions except critical permissions require reapproval. (2) ACCEPTED — Option A for lost/inaccessible/compromised old key: fail closed, revoke existing Device, enroll a new Device ID with no automatic session or grant transfer.
**Scope:** Device public-key rotation and lost-old-key exception policy. No new API, schema, credential, persistence or runtime recovery mechanism is authorized.

## 1. Accepted policy

1. The stable Device ID is preserved across planned public-key rotation.
2. The currently trusted key must prove possession and authorize the planned rotation.
3. The proposed new key must independently prove possession before activation.
4. The transition window is 24 hours from accepted rotation initiation to commit/expiry. During this window the old key remains the active trusted key; the new key is pending and cannot authenticate ordinary Device operations.
5. At commit, the new public key/fingerprint replaces the old key for that same Device ID.
6. All sessions for that Device are revoked atomically with the key replacement at commit.
7. Existing permissions are preserved except permissions classified as critical, which require explicit Owner reapproval before they become effective under the rotated key.
8. A rotation request is bound to a unique operation ID and Device ID. Replays must resolve to the same transition; competing rotations cannot create multiple active keys.

The 24-hour interval is a transition window, not permission for both keys to perform ordinary operations concurrently. The old key remains the active key until commit; the pending new key is accepted only for the rotation-specific proof/confirmation.

## 2. Planned rotation lifecycle

1. Authenticated Owner initiates rotation for an exact trusted Device.
2. Mother Core verifies the old-key proof, validates the new public-key format and verifies new-key proof.
3. A pending rotation record is created with immutable old/new fingerprints, Device ID, operation ID, start time and expiry.
4. The Device confirms possession of the new key during the 24-hour window.
5. At expiry/commit boundary, Mother Core rechecks Device status, Owner authorization and both proofs.
6. One commit replaces the key, revokes all Device sessions, preserves eligible grants and marks critical grants pending Owner reapproval.
7. Audit and notification obligations are created according to their approved contracts.
8. Failed/expired attempts leave the old key active and do not partially transfer permissions.

## 3. Accepted lost-old-key exception — Option A (2026-12-18)

The Owner selected Option A in Issue #1101. If the old private key is lost, inaccessible or suspected compromised, planned rotation aborts; old-key proof is never bypassed.

1. Revoke the existing Device only through the existing Device revoke proof contract, unchanged: fresh Owner password, one-time proof, bound to Owner session, revoke action and exact Device ID, 60-second TTL.
2. After successful revoke, use the existing pairing and Owner-approval flow to enroll a new Device identity with a new Device ID.
3. Do not preserve the old Device ID through aliases or transfer old sessions or permissions automatically.
4. The new Device starts without inherited sessions. New grants are issued under existing Owner controls; critical grants require explicit Owner approval.
5. Revoke and new enrollment remain separate lifecycle events. No audit schema or correlation field is added.

Options B, C and D are not selected. No new recovery API, schema, credential, persistence mechanism, database choice or authority design is introduced. This is a policy selection, not evidence that the runtime paths have already been verified.

The exact classification of “critical permissions” must still be bound to the existing permission catalogue and Owner-approved risk matrix before implementation. This packet does not invent a new permission taxonomy.

## 4. Required proof gates

- Wrong, revoked, stale or superseded old key cannot authorize rotation.
- New-key proof is verified before activation.
- A pending key cannot authenticate ordinary operations.
- Competing or replayed rotation requests cannot create multiple active keys.
- Commit has one outcome: key replacement, session revocation and permission disposition are atomic within the chosen implementation boundary.
- A failure before commit leaves the old key active; a lost response after commit is safely replayable.
- Critical grants remain ineffective until Owner reapproval.
- No private key, proof bytes, bearer token or recovery secret enters logs or audit records.
- Recovery, notification and audit references remain bound to the stable Device ID.

## 5. Implementation plan — not authorization to implement

1. Map existing Device identity, key fingerprint, session, grant and step-up records.
2. Define rotation state machine and stable idempotency identity.
3. Define exact critical-permission classification from the accepted permission catalogue.
4. Specify old/new-key proof envelopes and 24-hour expiry behavior.
5. Specify Owner-visible pending, committed, expired and failed states.
6. Implement one atomic commit boundary and session revocation.
7. Add failure injection for before-commit, after-commit/lost-response, concurrent starts, expired pending key and Owner revocation race.

**Gate:** the lost-old-key exception policy is now selected (Option A), but implementation evidence for the existing revoke and enrollment paths remains pending. Planned-rotation runtime implementation and production authority/persistence behavior remain separately gated. SQLite remains a Core Lite candidate only.

## 6. Supersession and non-claims

This packet supersedes the earlier statement that planned Device key rotation had no Owner contract. OQ-041-010 remains open for implementation, exception-path policy and proof evidence. Session bearer-token renewal is not public-key rotation.
