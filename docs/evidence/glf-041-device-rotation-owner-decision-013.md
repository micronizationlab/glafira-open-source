# GLAFIRA 041 — Owner decision: lost or compromised Device key (delta 013)

**Decision date:** 2026-12-18  
**Owner decision:** OPTION A ACCEPTED — STRICT FAIL-CLOSED  
**Source:** Owner response to PR #1102; decision issue #1101 (closed as completed); tracking issue #1118.

## Accepted rule

When the old Device key is lost, inaccessible, or suspected compromised during a planned rotation:

1. Abort the planned rotation. Do not bypass the old-key proof.
2. Revoke the existing Device using the existing `device.revoke` contract and its unchanged proof semantics.
3. Enroll the replacement as a **new Device identity with a new Device ID**.
4. Transfer no grants automatically. The new identity receives grants only through the existing enrollment and authorization rules.
5. Do not preserve the former Device ID through a recovery ceremony; do not introduce an offline recovery credential or recovery-key bypass.

The already accepted planned-rotation path remains unchanged when both old-key and new-key proofs are available: stable Device ID, 24-hour transition, old key active until commit, all Device sessions revoked at commit, eligible grants preserved, and critical grants reapproved by Owner.

## Rejected alternatives

- Option B (Owner-authorized continuity recovery retaining Device ID): rejected.
- Option C (offline recovery credential): rejected.
- Option D (indefinite unresolved hold without adopting a defined re-enrollment outcome): not selected; the strict fail-closed rule in A governs.

## Scope and non-claims

This is a policy/evidence decision only. It does not authorize a new API, schema, recovery factor, secret, state machine, permission-transfer path, production persistence mechanism, authority topology, epoch, fencing, or multi-instance design. It does not select SQLite or PostgreSQL. Existing `device.revoke` proof requirements and TTL are unchanged.

This decision closes the Owner-choice gate for the lost/compromised-old-key exception in OQ-041-010. It does **not** by itself close the entire Device rotation implementation gate: explicit critical-grant classification, commit-boundary implementation, runtime tests and production authority/persistence guarantees remain separately open.

## Effect on GLAFIRA 041

- OQ-041-010 Owner choice: **RESOLVED_BY_OWNER — OPTION A**.
- Planned rotation policy: unchanged.
- Lost-old-key behavior: strict fail-closed, revoke and re-enroll as new Device ID; no automatic grant transfer.
- 041 overall: **INCOMPLETE**.
- DeepSeek control review: **NOT_PERFORMED**.
- 047 and 042: remain paused.
- Production authority, persistence, database, epoch, fencing and multi-instance semantics: remain unselected.

## Verification references

- Decision packet: PR #1102.
- Original decision issue: #1101 (closed with the accepted decision).
- Evidence-update task: #1118.
