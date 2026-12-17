# GLAFIRA 041 — device public-key rotation implementation plan

**Status:** PLAN ONLY — implementation blocked pending authority/persistence contract.
**Governing evidence:** OQ-041-010 assessment (PR #915) and Owner decision packet dated 2026-12-17.
**Scope:** Core Lite planning boundary. No runtime, schema, API, Android/Windows or build changes.

## 1. Fixed owner decisions

- Preserve the stable Device ID.
- Planned rotation requires proof from both the old and new keys.
- The transition window is 24 hours.
- Revoke sessions at rotation commit.
- Preserve existing permissions; critical permissions require reapproval.
- If the old key is lost or compromised, fail closed. No recovery bypass, revoke-and-re-enroll shortcut or unilateral new-key substitution is authorized.

These decisions do not authorize an implementation until the commit authority and persistence contract are defined.

## 2. Proposed lifecycle — not yet an executable contract

1. **PREPARE:** authenticate the exact trusted Device and establish an idempotent rotation request bound to its stable Device ID, current key fingerprint and proposed new-key fingerprint.
2. **PROVE:** verify fresh proof of possession from both old and new keys. Reject missing, stale, mismatched, revoked or replayed proof.
3. **TRANSITION:** represent the owner-approved 24-hour transition window explicitly. The exact operations permitted to each key during this window remain unspecified; implementation must deny any operation not explicitly allowed by a later contract.
4. **COMMIT:** activate the new key, invalidate the old key, revoke all Device sessions, and preserve/re-evaluate grants under the critical-permission reapproval rule as one unambiguous authority transition.
5. **ABORT/EXPIRE:** leave the old key as the only trusted key only when no commit occurred and the old key remains valid. Never infer successful commit from timeout or partial evidence.
6. **LOST/COMPROMISED OLD KEY:** deny rotation. Require a separately owner-approved recovery contract; do not silently downgrade to new-key-only proof.

The state labels above are planning vocabulary, not approved database values or a schema proposal.

## 3. Required commit and persistence decision before code

The current evidence shows Core Lite SQLite transactions, but does not establish production single-writer authority, fencing, multi-instance exclusion, crash recovery or a canonical commit point across all relevant records.

Before implementation, the architecture contract must identify:
- which component is authoritative for the Device key transition;
- how concurrent rotation/revocation/recovery commands are serialized and fenced;
- the durable commit boundary for key fingerprint, session revocation, permission state and audit/outbox obligations;
- restart and uncertain-commit reconciliation by stable idempotency identity;
- how duplicate requests and stale writers are rejected;
- the exact Core Lite-only persistence behavior versus any future production behavior.

SQLite remains a Core Lite candidate only. This plan does not choose SQLite for production, PostgreSQL, another database, authority ownership or a fencing mechanism.

## 4. Proof gates for the later implementation PR

- Old-key proof and new-key proof are both required for planned rotation.
- New key is not trusted before successful commit.
- Old key cannot remain usable after commit.
- All Device sessions are revoked at commit, not before a successful commit.
- Stable Device ID is preserved.
- Existing grants are preserved except critical grants requiring explicit reapproval.
- Lost/compromised-old-key path has no bypass.
- Concurrent starts, replay, crash-before-commit and crash-after-commit have deterministic fail-closed outcomes.
- Audit and notification obligations are bound to the same committed transition without leaking key material or proof.
- No Android Ed25519 anomaly scope or Android/Windows build is touched.

## 5. Explicitly blocked

No implementation begins until the authority/persistence/commit contract in section 3 is accepted. This document does not close OQ-041-010, select a production database, select fencing, or authorize a recovery bypass.
