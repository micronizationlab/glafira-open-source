# GLAFIRA 041 — controlling closeout status delta 010

**Date:** 2026-12-17
**Governing issue:** #1090
**Status:** 041 INCOMPLETE.
**DeepSeek control review:** NOT_PERFORMED.
**Review path:** Owner accepted the documented provisional alternate review and residual risks in #862. This is not DeepSeek review or architectural approval.

## 1. Accepted Owner policy

| Area | Accepted policy | Remaining qualification |
|---|---|---|
| Audit retention | SECURITY: 365 days; OPERATION: 365 days; DELIVERY: 90 days; AUTHORITY: 7 years | Core Lite defaults are implementation evidence, not a legal-compliance certification or production retention guarantee. |
| Audit governance | Owner may place/release legal holds; Owner and explicitly granted Security Auditors may read; redacted export is Owner-only | Core Lite role/access implementation exists; production authorization and storage remain unselected. |
| Recovery notifications | Immutable recipient snapshot at source-event commit; authenticated Mother Core polling; bounded exponential full-jitter retries; seven-day expiry; delivery and acknowledgement are separate | Current implementation is Core Lite outbox evidence only; no production delivery service or availability guarantee. |
| Device key rotation | Stable Device ID; old-key and new-key proof; 24-hour transition; revoke Device sessions at commit; critical grants require Owner reapproval | Lost/compromised old-key path remains fail-closed. Critical-grant classification and runtime implementation remain open. |
| Step-up | Risk model C selected | Per-action tier, factor, freshness, TTL, binding, replay/consumption and failure mapping remain unaccepted. |
| Android TLS | Direction accepted: OkHttp CertificatePinner with SPKI SHA-256 current and backup pins | Authenticated pin values, canonical hostname and permitted no-build source-validation path remain absent. |
| Sessions | Seven-day absolute session-family ceiling accepted | PR #925 implements the Core Lite slice; production time authority/rollback guarantees remain open. |

The values above are Owner policy decisions recorded by Issue #1090. They supersede older decision-packet statements that those specific values were wholly unselected; they do not rewrite the pinned v0.1 contract.

## 2. Merged Core Lite implementation evidence

- **Audit:** PRs #959, #964, #965 and #966 add source-transition Audit coverage; #967 adds Owner-managed Security Auditor grants, Owner/Security Auditor reads and Owner-only bounded redacted export; #970 implements retention purge and legal holds; #978 proves access-journal failure is fail-closed; #983 redacts opaque session identifiers in exports. Current Core Lite retention defaults are SECURITY 365 days, OPERATION 365 days, DELIVERY 90 days and AUTHORITY 7 years.
- **Notifications:** #932 provides the Core Lite outbox; #964 snapshots recovery recipients with source-event commit; #979 provides authenticated Device-bound polling and acknowledgement; current retry is bounded exponential full jitter, with a seven-day expiry.
- **Recovery concurrency:** #903 enforces one pending recovery ID; same-ID retry is idempotent, a different ID conflicts and cannot replace it. #907 adds recovery failure-injection coverage.
- **Session family expiry:** #925 enforces the seven-day absolute family deadline at protected-write authorization in Core Lite.
- **Policy revision:** #921 binds Core Lite protected operations to the current policy revision and rejects stale revision at the protected-write boundary.
- **Core Lite network isolation:** #919/#922 close OQ-041-015 only for the executable loopback-only local control boundary.
- **Bridge TLS:** #1058 adds the Core Lite filesystem/SQLite saga with audit intent/completion, idempotency, compare-before-write compensation, quarantine, startup reconciliation and failure-injection tests.

These are Core Lite/test-harness facts. They do not establish production database durability, distributed atomicity, server deployment topology, multi-instance fencing or production authority.

## 3. Remaining implementation and acceptance gates

1. **Device public-key rotation:** no in-place rotation lifecycle is implemented. Translate the accepted policy into an independently reviewed Core Lite contract and tests. Preserve stable Device ID, prove possession of both old and new keys, enforce the full 24-hour transition, revoke all Device sessions at commit, and require Owner reapproval for critical grants. Lost/compromised old-key rotation must fail closed. Do not infer which grants are critical until the exact permission classification is recorded.
2. **Generic step-up:** risk model C is selected, but the per-action acceptance matrix is incomplete. Do not implement a generic verifier or migrate routes until every protected action has accepted tier, proof factor, freshness, TTL, binding, replay/consumption and failure semantics.
3. **Android TLS:** current/backup SPKI pins and canonical production hostname are not supplied as authenticated Owner-controlled material. No placeholder or inferred pin may be used. Android integration remains blocked until the exact pin material and permitted no-build validation path are supplied.
4. **Production authority/persistence:** authority, database, transaction model, epochs, fencing, multi-instance semantics and production audit/notification durability remain unselected. Do not choose PostgreSQL.
5. **DeepSeek:** control review remains NOT_PERFORMED. The Owner-accepted alternate review is the accepted current control-review path; never report it as DeepSeek approval.

## 4. Current disposition

- **041 remains INCOMPLETE.**
- The Core Lite slices above are implemented only within their documented boundaries.
- No production authority, database, persistence, fencing, epoch or multi-instance decision is made.
- PR #899 remains Draft and frozen.
- 047 and 042 remain paused.
- No Android or Windows build, production Bridge traffic approval, authenticated SPKI pin material or production rollout is inferred.
