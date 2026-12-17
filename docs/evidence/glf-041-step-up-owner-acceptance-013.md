# GLAFIRA 041 — per-action Step-up Owner acceptance proposal 013

**Issue:** #1126  
**Basis:** merged PR #1097 and accepted risk model C  
**Decision status:** PROPOSAL ONLY — not accepted by Owner  
**Runtime status:** NOT_AUTHORIZED

## 1. Global invariants

- Each action has its own stable action ID, target, initiator, live grant, factor, freshness, session/action/target binding, replay rule, expiry/revocation/policy-revision behavior, audit/notification obligation and no-effect denial behavior.
- A proof for one action or target never authorizes another action or target.
- One-time proof consumption must be atomic with the protected mutation.
- Every protected mutation revalidates current policy at commit; stale policy yields no effect and no receipt.
- No shared generic step-up token or universal proof TTL is introduced.
- The existing `identity.device.revoke` proof is preserved exactly: fresh Owner password, one-time, Owner-session/action/exact-Device binding, 60-second TTL. No change to its implementation or tests.
- Recovery start/complete retain the already accepted recovery ceremony; no generic step-up proof replaces the recovery key, 24-hour delay, or trusted-device/no-active-device branches.

## 2. Candidate factor and freshness policy

| Tier | Proposed use | Candidate factor | Proposed freshness | Required binding |
|---|---|---|---|---|
| R0 | Read-only or non-privileged access | Existing authenticated session and live authorization | Current session validity | Session + requested resource |
| R1 | Reversible, lower-impact mutation | Existing authenticated Owner session or Device session plus current live grant; no extra factor | Current session validity | Session + action + exact target |
| R2 | Privilege grant, device trust, restore verification or consequential rollback | Fresh Owner password; action-specific one-time proof | 60 seconds (proposal) | Owner session + stable action ID + exact target + one-time nonce |
| R3 | Recovery-key rotation, Bridge TLS trust changes, staged restore or irreversible purge | Fresh Owner password plus Ed25519 proof-of-possession from an active trusted Device; action-specific one-time proof | 30 seconds (proposal) | Owner session + stable action ID + exact target/generation + one-time nonce |

R2/R3 proof records are proposed as separate action-bound records. The same TTL value appearing on several rows does not create a shared proof token or authorize reuse across actions. Owner may set different freshness values per action.

If the required trusted Device proof for a proposed R3 action is unavailable, the proposal is fail-closed. Recovery start/complete are the exception only because their already accepted recovery ceremony explicitly defines the no-active-trusted-device branch.

## 3. Candidate per-action mapping

| Action ID | Candidate tier | Proposed factor / freshness | Notes |
|---|---|---|---|
| identity.owner.recovery.start | R3 ceremony | Existing recovery-key + 24-hour ceremony; active trusted Device Ed25519 PoP when available | Preserve accepted recovery rules; no generic step-up substitution |
| identity.owner.recovery.complete | R3 ceremony | Existing recovery-key + accepted trusted-device/no-device branch | Preserve existing proof and exact recovery attempt binding |
| identity.owner.recovery_key.rotate | R3 | Fresh Owner password + trusted Device Ed25519 PoP; 30s proposal | Separate action-bound proof |
| identity.device.pairing.create | R2 | Fresh Owner password; 60s proposal | Bind pairing request and proposed Device identity |
| identity.device.pairing.cancel | R1 | Current Owner session; no extra factor | Bind exact pairing request |
| identity.device.approve | R2 | Fresh Owner password; 60s proposal | Bind exact Device ID and approval action |
| identity.device.operations_write.grant | R2 | Fresh Owner password; 60s proposal | Bind exact Device ID and exact grant set |
| identity.device.operations_write.revoke | R1 | Current Owner session; no extra factor | Narrowing a grant; exact Device/grant binding |
| identity.device.projects_read.grant | R1 | Current Owner session; no extra factor | Exact Device/project scope binding |
| identity.device.projects_read.revoke | R1 | Current Owner session; no extra factor | Exact Device/project scope binding |
| identity.device.revoke | R2 existing | Existing proof unchanged; 60s | EXISTING_PROOF — DO NOT CHANGE |
| identity.bridge_tls.stage | R3 | Fresh Owner password + trusted Device Ed25519 PoP; 30s proposal | Bind generation ID and certificate fingerprint |
| identity.bridge_tls.activate | R3 | Fresh Owner password + trusted Device Ed25519 PoP; 30s proposal | Bind generation and idempotency key |
| identity.bridge_tls.disable | R3 | Fresh Owner password + trusted Device Ed25519 PoP; 30s proposal | Bind exact disable operation |
| identity.bridge_tls.retire | R3 | Fresh Owner password + trusted Device Ed25519 PoP; 30s proposal | Bind exact generation |
| bridge.device.operation.submit | R1 | Device session + live `device:operations:write` grant | Higher-risk operation types require a separate action classification |
| owner.task.create | R1 baseline | Owner session; elevate consequential task kinds to R2/R3 | Task-kind allowlist must be explicit |
| owner.task.cancel | R1 | Owner session | Bind exact task ID |
| owner.task.retry | R1 baseline | Owner session; elevate consequential retry kinds to R2/R3 | Bind exact task ID and retry generation |
| owner.backup.pre_update | R1 | Owner session | Bind backup operation |
| owner.backup.restore_drill | R2 | Fresh Owner password; 60s proposal | Bind exact backup ID and drill |
| owner.backup.stage_restore | R3 | Fresh Owner password + trusted Device Ed25519 PoP; 30s proposal | Bind backup ID and staged generation |
| owner.memory.create | R1 | Owner session | Bind memory scope |
| owner.memory.update | R1 | Owner session | Bind exact memory ID |
| owner.memory.rollback | R2 | Fresh Owner password; 60s proposal | Bind memory ID and target version |
| owner.memory.delete | R1 | Owner session | Must distinguish soft-delete from irreversible purge |
| owner.memory.purge | R3 | Fresh Owner password + trusted Device Ed25519 PoP; 30s proposal | Irreversible purge; exact memory ID and action binding |

## 4. Explicit non-decisions

- This proposal does not accept any tier, factor, TTL or proof format.
- No generic step-up runtime, shared token service, API, schema, database table, migration, permission change or new authentication factor is authorized.
- No production persistence, database, authority, epoch, fencing or multi-instance semantics are selected.
- Existing `device.revoke` proof and accepted Owner recovery ceremony remain unchanged.
- No proof may be reused across actions or targets.

## 5. Owner decision requested

Please accept or amend the proposed per-action tier/factor/freshness mapping in Issue #1126. Until the Owner decision is recorded, the register remains a draft, generic step-up runtime remains NOT_AUTHORIZED, and GLAFIRA 041 remains INCOMPLETE.
