# GLAFIRA 041 — per-action step-up register (Owner review draft 012)

**Snapshot:** 2026-12-17
**Issue:** #1096
**Decision state:** risk model C is accepted; every tier/proof assignment in this document is a proposal and remains OWNER_DECISION_REQUIRED.
**Implementation state:** NOT_AUTHORIZED. This document does not change runtime behavior.

## 1. Rules applied

1. Risk model C is the selected decision structure, not blanket approval of the example tiers in the Owner packet.
2. Every action must have its own stable action ID, target type, initiator, live grant, proof factor, freshness, TTL, session/action/target binding, replay rule, expiry/revocation/policy-revision behavior, audit/notification obligations and no-effect denial proof.
3. An action absent from an accepted register defaults to least-privilege denial for privileged mutation. It does not inherit a neighboring action's proof.
4. Existing device.revoke proof remains exactly as implemented: fresh Owner password, one-time proof, bound to the Owner session, action and exact Device ID, 60-second TTL. This is not a universal step-up token.
5. No generic step-up service, shared token format, universal TTL or new factor is authorized by this draft.

## 2. Current action inventory and candidate classification

The tiers below are proposals only. A candidate R0/R1 does not waive existing authentication, session, live permission, input validation or audit requirements.

| Proposed action ID | Current route / source | Initiator and observed guard | Candidate tier | Proof / binding proposal | Decision status |
|---|---|---|---|---|---|
| identity.owner.recovery.start | POST /auth/recovery/start and /challenge | Owner recovery ceremony; challenge state and rate controls | R3 | Keep ceremony-specific proof; bind Owner and recovery request; no generic step-up substitution | OWNER_DECISION_REQUIRED |
| identity.owner.recovery.complete | POST /auth/recovery/complete | Owner recovery completion; trusted-device proof is required by current implementation | R3 | Preserve trusted-device proof; bind exact recovery request and new Owner credential transition | OWNER_DECISION_REQUIRED |
| identity.owner.recovery_key.rotate | POST /auth/recovery-key/rotate | Active Owner session plus fresh Owner password verification | R3 | Candidate fresh Owner reauthentication bound to the key-rotation operation; exact proof type/TTL unselected | OWNER_DECISION_REQUIRED |
| identity.device.pairing.create | POST /devices/pairing | Pairing flow; no generic Owner step-up is established by the route alone | R2 | Bind pairing request and proposed Device identity; preserve current pairing proof and require Owner approval before trust | OWNER_DECISION_REQUIRED |
| identity.device.pairing.cancel | POST /devices/pairing/cancel | Pairing cancellation flow | R1 | Bind exact pairing request; no extra factor proposed unless cancellation affects an approved Device | OWNER_DECISION_REQUIRED |
| identity.device.approve | POST /devices/{device_id}/approve | Active Owner session via _require_owner_async | R2 | Candidate fresh Owner proof bound to exact Device ID and approval action; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| identity.device.operations_write.grant | POST /devices/{device_id}/operations-write | Active Owner session; updates a Device write grant | R2 | Candidate fresh Owner proof bound to Device ID and exact grant set; proof TTL unselected | OWNER_DECISION_REQUIRED |
| identity.device.operations_write.revoke | POST /devices/{device_id}/operations-write | Active Owner session; narrows a Device write grant | R1 | Active Owner session plus exact Device/grant binding; additional factor may be unnecessary but requires acceptance | OWNER_DECISION_REQUIRED |
| identity.device.projects_read.grant | POST /devices/{device_id}/projects-read | Active Owner session; grants shared reads | R1 | Active Owner session and exact Device/project scope binding | OWNER_DECISION_REQUIRED |
| identity.device.projects_read.revoke | POST /devices/{device_id}/projects-read | Active Owner session; narrows shared reads | R1 | Active Owner session and exact Device/project scope binding | OWNER_DECISION_REQUIRED |
| identity.device.revoke | POST /devices/{device_id}/revoke-proof and /revoke | Existing fresh Owner password proof, one-time, exact session/action/Device binding, 60-second TTL | R2 | Preserve the current implementation and tests without widening or changing the proof contract | EXISTING_PROOF — DO NOT CHANGE |
| identity.bridge_tls.stage | POST /bridge/tls/stage | Active Owner session; stages a new certificate generation | R3 | Candidate fresh Owner proof bound to generation ID and certificate fingerprint; exact factor/TTL unselected | OWNER_DECISION_REQUIRED |
| identity.bridge_tls.activate | POST /bridge/tls/activate | Active Owner session; changes active Bridge certificate generation | R3 | Candidate fresh Owner proof bound to exact generation and idempotency key; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| identity.bridge_tls.disable | POST /bridge/tls/disable | Active Owner session; disables Bridge TLS | R3 | Candidate fresh Owner proof bound to the disable operation; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| identity.bridge_tls.retire | POST /bridge/tls/retire | Active Owner session; retires a certificate generation | R3 | Candidate fresh Owner proof bound to exact retired generation; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| bridge.device.operation.submit | POST /bridge/v1/operations | Device session plus live device:operations:write scope | R1* | Device session/grant and operation ID binding; no Owner step-up token. *Operation type may require higher tier when separately classified | OWNER_DECISION_REQUIRED |
| owner.task.create | POST /owner/v1/task-queue | Owner authorization; write execution path | R1* | Owner session and task/action binding; high-impact task kinds must be separately classified | OWNER_DECISION_REQUIRED |
| owner.task.cancel | POST /owner/v1/task-queue/{task_id}/cancel | Owner authorization; pending/running task state checked | R1 | Owner session and exact task ID binding; no additional factor proposed | OWNER_DECISION_REQUIRED |
| owner.task.retry | POST /owner/v1/task-queue/{task_id}/retry | Owner authorization; failed task state checked | R1* | Owner session and exact task ID binding; retry of a consequential task may require a higher tier | OWNER_DECISION_REQUIRED |
| owner.backup.pre_update | POST /owner/v1/backup/pre-update | Owner authorization; creates a verified pre-update backup | R1 | Owner session and backup operation binding | OWNER_DECISION_REQUIRED |
| owner.backup.restore_drill | POST /owner/v1/backup/restore-drill | Owner authorization; verifies backup using recovery material | R2 | Candidate fresh Owner proof bound to backup ID and drill operation; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| owner.backup.stage_restore | POST /owner/v1/backup/stage-restore | Owner authorization; stages a verified restore generation | R3 | Candidate fresh Owner proof bound to backup ID, staged generation and restore operation; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| owner.memory.create | POST /owner/v1/memory | Owner authorization plus rate limiting | R1 | Owner session and memory scope binding | OWNER_DECISION_REQUIRED |
| owner.memory.update | PUT /owner/v1/memory/{memory_id} | Owner authorization plus rate limiting | R1 | Owner session and exact memory ID binding | OWNER_DECISION_REQUIRED |
| owner.memory.rollback | POST /owner/v1/memory/{memory_id}/rollback | Owner authorization plus rate limiting | R2 | Candidate fresh Owner proof bound to memory ID and target version; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| owner.memory.delete | DELETE /owner/v1/memory/{memory_id} | Owner authorization plus rate limiting | R1 | Owner session and exact memory ID binding; distinguish soft-delete from irreversible purge | OWNER_DECISION_REQUIRED |
| owner.memory.purge | POST /owner/v1/memory/{memory_id}/purge | Owner authorization plus rate limiting; irreversible purge semantics | R2 | Candidate fresh Owner proof bound to exact memory ID and purge action; factor/TTL unselected | OWNER_DECISION_REQUIRED |
| owner.model.generate | POST /owner/v1/model/generate | Valid Owner session; bounded request messages; local Model Router dispatch | OUT OF STEP-UP SCOPE | Owner explicitly chose to retain current Owner-session authentication only; no action-bound Step-up proof is required for this route | OWNER-DECIDED — SESSION ONLY |

## 3. Cross-cutting controls required for every accepted action

- **Session:** reject missing, revoked, expired or absolute-expired sessions. Renewal must not extend the seven-day session-family ceiling.
- **Policy revision:** stale policy-version operations must fail at the protected-operation commit boundary; do not treat successful initial authentication as sufficient.
- **Target binding:** proof must bind the exact target object and action; a proof for one Device, certificate generation, backup, memory or task cannot authorize another.
- **Replay/concurrency:** one-time proof consumption and idempotency must be atomic with the protected mutation. A replay returns the original result or a denial; it cannot create a second effect.
- **Audit:** security-relevant success and denial outcomes must follow the accepted Audit contract. Do not log bearer tokens, raw proof, recovery material or secrets.
- **Notifications:** create obligations only where the accepted notification contract requires them; delivery and application acknowledgement remain distinct.
- **Denial:** invalid, stale, replayed or wrong-target proof must produce no mutation, no grant, no receipt and no sensitive target-existence leak.
- **Device operations:** Device-scoped actions require a live Device session and current scoped grant; they must not be converted into Owner step-up actions by accident.

## 4. Explicitly excluded or not yet present

- No generic authority transfer, production fencing, database migration or PostgreSQL choice is included.
- No Android TLS pin update or Device key rotation implementation is included; their Owner decision packets retain separate gates.
- No new action is invented for generic permission escalation, policy administration or multi-person approval where no current route exists.
- `owner.model.generate` is explicitly OUT OF STEP-UP SCOPE by Owner decision: retain existing Owner-session authentication only; no R0–R3 tier or proof factor is assigned. See §6.
- Session login, renewal, logout and notification acknowledgement remain their own authentication/session contracts; they are not automatically assigned a generic step-up proof.

## 5. Owner decision requested

Please accept, reject or amend the proposed tier for each remaining listed action and specify the proof factor and TTL for every R2/R3 action. The `owner.model.generate` route is already decided as Owner-session-only and is not part of the pending decision request. Until the remaining action register is accepted, the table remains a planning draft and generic step-up implementation remains blocked.

**Current disposition:** risk model C accepted; action register not accepted; generic step-up runtime NOT_AUTHORIZED; GLAFIRA 041 remains INCOMPLETE.


## 6. Owner disposition — `owner.model.generate` (2026-12-18)

**Decision: retain Owner-session authentication only; do not require mandatory Step-up for this route.**

- `POST /owner/v1/model/generate` remains protected by the existing valid Owner session.
- Do not assign an R0–R3 Step-up tier, introduce a fresh proof factor, or require an action-bound Step-up token for this route.
- Existing session validity, expiry and revocation checks remain in force. Existing bounded-request handling and Model Router dispatch controls remain in force; this decision does not weaken or bypass them.
- This is a route-specific exclusion only. It does not decide Step-up treatment for other Owner actions or accept the rest of the draft action register.

**Status:** OWNER DECISION RECORDED — SESSION ONLY. Generic Step-up runtime remains NOT_AUTHORIZED pending acceptance of the remaining per-action matrix.
