# GLAFIRA 041 — current residual reconciliation 016

**Snapshot:** 2026-12-18  
**Status:** GLAFIRA 041 INCOMPLETE  
**Purpose:** Reconcile merged Core Lite / Windows Desktop implementation evidence against the older residual assessment. This is an evidence-only delta; historical sections remain intact.

## 1. Newly merged implementation evidence

| PR | Merged result | Exact closure boundary | Not established |
|---|---|---|---|
| #1214 | Planned Device public-key rotation in Core Lite | Old-key and new-key proof, stable Device ID, accepted 24-hour transition, commit-time session invalidation and grant handling, with failure/replay coverage | Production authority, multi-instance atomicity, production persistence, epoch/fencing or transaction guarantees |
| #1239 | End-to-end R2 Device grant Step-up in Core Lite and authenticated Windows Desktop | Fresh Owner password verification; one-use, action/Device/session/policy-bound proof for exactly `device.operations_write` and `device.shared_read`; 60-second maximum; atomic consumption; Desktop confirmation; v24-to-v25 migration on isolated restore copies | R1 Security Auditor co-authorization; independent R3 factor; generic Step-up for every action; production authority or persistence |
| #1240 | R3 Owner memory purge fail-closed | Valid Owner requests receive `403 R3_SECOND_FACTOR_UNAVAILABLE`; no repository mutation, hard delete, version removal or content disclosure; unauthorized callers are denied | A working permanent-purge feature or an independent R3 factor |

## 2. Owner decisions preserved

- `POST /owner/v1/model/generate` remains under the active Owner-session authentication only. It is outside mandatory Step-up. Do not reopen this decision.
- The R2 Step-up scope is exactly the two Owner-managed Device grants above. Do not generalize the R2 proof to R3 actions.
- Planned same-identity Device key rotation preserves the stable Device ID only when both old-key and new-key proofs are available and the accepted transition rules are met.
- Lost, inaccessible or suspected-compromised old Device key remains Option A: abort planned rotation, revoke the old Device under the existing `device.revoke` proof, then re-enroll a new Device ID with no automatic session or grant transfer.
- `device:operations:write` remains CRITICAL and requires exact Owner reapproval after planned rotation. `device:projects:read` remains NON-CRITICAL and is preserved only while live, unexpired and valid under the current policy revision. Unknown/future grants fail closed.

## 3. Current residual OQ disposition

| OQ / area | Current status |
|---|---|
| OQ-041-001 production authority, persistence, epoch/fencing and transaction guarantees | OPEN — separate Owner architecture decision. No database or production writer topology is selected. |
| OQ-041-004 Core Lite policy-revision enforcement | CLOSED FOR CORE LITE only, per prior merged evidence; no production or multi-instance guarantee. |
| OQ-041-005 Audit | CLOSED FOR CORE LITE per Owner acceptance. Production durability, authority coupling and cross-instance guarantees remain deferred. |
| OQ-041-006 Notifications | CLOSED FOR CORE LITE per Owner acceptance. Production delivery/durability guarantees remain deferred. |
| OQ-041-008 Core Lite session absolute-expiry behavior | CLOSED FOR CORE LITE per prior merged evidence; do not generalize to production. |
| OQ-041-009 Step-up | Owner R0-R3 matrix accepted. R2 Device grant runtime is now implemented by #1239. R1 remains unavailable without independent Security Auditor co-authorization; R3 remains unavailable without an independent second factor. R3 memory purge remains fail-closed under #1240. |
| OQ-041-010 planned Device key rotation | Core Lite implementation merged in #1214 under the accepted policy. Production commit/authority guarantees remain open. |
| OQ-041-011 Android Ed25519 anomaly | Existing scoped Owner decision remains protected and unchanged. |
| OQ-041-012 Android Bridge TLS | IMPLEMENTATION BLOCKED pending Owner-supplied canonical production hostname, authenticated current and backup SPKI pins, overlap conditions and provenance. No substitute values may be generated. |
| OQ-041-013 backup/restore and revoked-identity lifecycle | The #1239 v24-to-v25 isolated Core Lite restore migration is covered. The wider residual and production guarantees are not closed; PR #899 remains Draft/frozen. |
| OQ-041-014 local identity migration / 042 | Deferred; do not start 042. |
| OQ-041-015 Core Lite isolation | Closed only for the existing executable loopback-only boundary; no production deployment or Android rollout claim. |
| DeepSeek control review | NOT_PERFORMED unless a separately verifiable review artifact is produced. |

## 4. Remaining work, ordered

1. Obtain the exact Android TLS Owner inputs (canonical hostname, authenticated current/backup SPKI pins, overlap and provenance). Until then, do not change Android TLS runtime, trust managers, Gradle manifests or lockfiles, and do not run Android/Windows builds.
2. Keep R1 operations fail-closed until a separately authenticated Security Auditor co-authorization mechanism is designed, accepted and tested.
3. Keep R3 operations, including permanent memory purge, fail-closed until an independent action-bound second-factor provider is designed, accepted and tested.
4. Preserve production authority/persistence, database selection, transaction model, epoch/fencing and multi-instance guarantees as separate Owner architecture decisions. Do not choose PostgreSQL.
5. Complete the required independent DeepSeek control review; do not describe the alternate review as equivalent.
6. Reconcile remaining backup/restore and revoked-identity lifecycle evidence without unfreezing PR #899 or starting 047.

## 5. Explicit non-claims and boundaries

- **GLAFIRA 041 is not complete.**
- This delta does not implement R1 co-authorization, an R3 second factor, Android TLS, production audit/notification delivery, production persistence, authority fencing or multi-instance transactions.
- Core Lite remains a development/test harness, not production Mother Core authority.
- No production database, PostgreSQL, writer topology, epoch, fencing or transaction mechanism is selected.
- No Android TLS source, dependency, manifest, lockfile or build change is authorized by this reconciliation.
- 042 and 047 remain paused. PR #899 remains Draft and frozen.
- No subproject runtime block, WS17 commercial material, RRS, Voice or unrelated scope is included.

This document supersedes earlier residual-status statements only where it explicitly records the merged effects of PRs #1214, #1239 and #1240. Earlier sections remain historical evidence.
