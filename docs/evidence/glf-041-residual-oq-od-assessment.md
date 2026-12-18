# GLAFIRA 041 — residual OQ / OD evidence assessment

**Snapshot:** 2026-12-17
**Status:** 041 INCOMPLETE — residual contract and implementation gates remain.
**DeepSeek control review:** NOT_PERFORMED.
**Alternate review:** owner accepted the documented provisional alternate review and residual risks in Issue #862; this is not DeepSeek review or architectural approval.
**Implementation:** PRs #890–#893 merged. Their merge does not close the remaining OQ/OD set.

## 1. Authority and scope boundaries

- Mother Core remains the sole authority for shared identity and recovery state.
- Core Lite is a dev/test harness only. Existing SQLite behavior below is implementation evidence for that harness; it does not select production persistence or authority topology.
- SQLite remains a candidate only. No PostgreSQL, database, production persistence, fencing, epoch, multi-instance or transaction mechanism is selected here.
- The pinned identity-transition-contract-suite-v0.1.md at commit bf36c1ff1a5a481897d59924e1a5f935d65fec9e is immutable evidence. This assessment does not rewrite it or change its status.
- 047 is paused until 041 is complete. PR #899 remains Draft and is not authorized to merge. 042 migration is not started.

## 2. Owner decisions already resolved

| Item | Disposition | Evidence / qualification |
|---|---|---|
| Recovery minimum delay | RESOLVED_BY_OWNER | Minimum 24 continuous hours. This is a minimum delay, not a recovery-key expiry. |
| Clock safety | RESOLVED_BY_OWNER | Mother Core time.monotonic_ns(); wall-clock changes do not advance the delay. After process restart, the next recovery operation re-anchors the attempt and requires a fresh full 24 hours. |
| Recovery with active trusted devices | RESOLVED_BY_OWNER | Recovery key plus Ed25519 proof-of-possession from a currently trusted device, bound to the exact recovery attempt and challenge. |
| Recovery with no active trusted devices | RESOLVED_BY_OWNER | Recovery key plus the full 24-hour delay; no device proof is available or required. |
| Recovery key lifecycle | RESOLVED_BY_OWNER | Key remains valid until explicitly replaced. Rotation invalidates pending recovery. Without the key, recovery is impossible. |
| Email / support | RESOLVED_BY_OWNER | Neither is recovery proof. |
| Notification obligation | RESOLVED_AS_POLICY_REQUIREMENT | Active devices must be notified. Durable obligation schema, delivery, retries and evidence remain OPEN. |

Primary evidence: docs/architecture/contracts/recovery-evidence-plan-v0.1.md (merged PR #872), PR #892 implementation and the owner decision recorded on Issue #862.

## 3. Identity token and step-up proof — implementation facts

These are facts about the current Core Lite implementation, not a new production mechanism selection.

### 3.1 Session token / verifier

- Owner bearer token is generated with secrets.token_urlsafe(32) (256 bits of source entropy).
- The database stores SHA-256(token) in auth_sessions.token_hash, not the open bearer token.
- Current code constants: owner session lifetime 12 hours; device session lifetime 15 minutes.
- The pinned v0.1 contract's candidate seven-day absolute session ceiling is not an accepted owner policy value. The current code's 12h / 15m TTLs are implementation facts; do not silently relabel them as a production absolute-expiry policy.
- A successor contract must distinguish session TTL from an absolute lifetime ceiling and specify whether renewal can extend the latter. No new expiry value is selected here.

Evidence: apps/mother-core/src/glafira_core/identity.py (_SESSION_LIFETIME, _DEVICE_SESSION_LIFETIME, _token_hash, owner login/session issuance); apps/mother-core/src/glafira_core/database.py (auth_sessions schema).

**Disposition:** EVIDENCE_AVAILABLE; contract reconciliation required before declaring the complete session-lifetime OQ closed.

### 3.2 Owner step-up proof

Current implementation for the specific device.revoke action:

- Fresh owner password verification uses the accepted Argon2id password verifier.
- Proof is a random secrets.token_urlsafe(32) value; only its SHA-256 hash is stored.
- Proof is bound to the hash of the current owner-session token, action device.revoke, and exact device ID.
- TTL is 60 seconds.
- A new proof invalidates prior unconsumed proofs for the same session/action/device.
- Consumption and device revocation occur under the same SQLite write transaction in the current Core Lite implementation.
- Five failed password checks produce a five-minute lockout. This is current code behavior, not a general policy for every proof type.
- Do not generalize this proof format or TTL to other critical actions without an explicit contract.

Evidence: identity.py (issue_owner_action_proof, revoke_device); database.py (owner_action_proofs); PR #344 / #349 lineage and merged 041 implementation.

**Disposition:** EVIDENCE_AVAILABLE for device.revoke; generic step-up scope remains OPEN until the action matrix and proof requirements are reconciled.

## 4. Audit — current state and required closure

The v0.1 contract's Section G provides an 11-event audit catalogue and forbids passwords, recovery keys, private keys, open session tokens, raw challenges, backup keys, owner content, chat payloads, prompts and model output. It defines symbolic retention classes only.

Repository inspection of the current Mother Core identity path found:
- no durable general identity-audit event table or audit writer in identity.py, identity_api.py or database.py;
- selected warning logs for authentication / step-up failures contain bounded event metadata, not a durable transition history;
- per-device grant event records are narrower than the required Owner / Device / Session / Permission / Recovery audit stream.

| Audit question | Status | Required closure |
|---|---|---|
| Event schema | PARTIALLY_SPECIFIED | Normalize Section G into a versioned allowlist schema: event ID, correlation ID, opaque object refs, transition, result/reason class, policy revision where available, safe timestamp evidence and affected-object counts. No arbitrary payload field. |
| Retention | OWNER_DECISION_REQUIRED | Choose explicit durations for SECURITY, AUTHORITY, OPERATION and DELIVERY classes, plus legal hold / deletion rules. Current contract has no numeric periods. |
| Access | OWNER_DECISION_REQUIRED | Define append/read/export roles. Recommended least-privilege baseline for owner review: Mother Core append-only; Owner-only read; no client, support or external-provider access; no default export. This is a proposal, not a selected policy. |
| Redaction | PARTIALLY_SPECIFIED | Preserve the v0.1 forbidden-field list; define an allowlist serializer and tests that reject secrets, payloads, prompts, model output and free-form exception text. |
| Audit storage unavailable | PRINCIPLE_FIXED / IMPLEMENTATION_OPEN | Security-critical transitions fail closed with AUDIT_UNAVAILABLE; no success receipt or state transition may be reported. The durable storage/transaction mechanism and operational recovery path remain unselected. |

No audit implementation or retention/access policy is approved by this assessment. Before implementation, the owner must resolve retention and access policy; persistence/transaction mechanics remain subject to the separate authority decision.

## 5. Recovery — notification, concurrency, limits and failure evidence

### 5.1 Active-device notification

- Owner-selected requirement: notify active trusted devices about recovery.
- Contract semantics: create a durable notification obligation separately from delivery; delivery failure must not be reported as delivery success and must not silently roll back a committed recovery.
- Current identity runtime has no durable notification outbox / delivery worker / delivery evidence path.
- Required event minimum: recovery started, recovery completed, and recovery-key replacement where it affects an active recovery. Message body must be generic and must not contain recovery keys, proof, secrets or private owner content.
- Retry, unavailable-device, expiry and acknowledgement semantics remain to be specified.

**Disposition:** OWNER POLICY RESOLVED; IMPLEMENTATION OPEN. Delivery mechanism is not selected.

### 5.2 Concurrent recovery starts — concrete current-code discrepancy

Current IdentityStore.start_owner_recovery behavior:
- BEGIN IMMEDIATE serializes writes in the current SQLite harness.
- A repeated start with the same recovery ID resumes the same pending record.
- A start with a different recovery ID replaces the single pending record and re-anchors a fresh 24-hour interval.

The v0.1 race table requires one pending recovery flow. The current “different ID replaces pending flow” behavior is not a proven safe resolution of that contract and can let a second attempt reset/supersede the first.

**Required correction for the next implementation task:** first accepted recovery ID remains the active attempt; same ID is idempotent; a distinct ID receives a conflict and cannot replace or reset the pending attempt. Only an explicit abort/expiry or completed lifecycle may permit a new ID. This is derived from the existing one-pending-flow invariant, not a new database/locking selection. Add deterministic competing-start tests.

**Disposition:** OPEN_IMPLEMENTATION_GAP.

### 5.3 Rate-limit / lockout evidence

Current implementation evidence:
- Owner password / step-up failure counter: five failures trigger a five-minute lockout.
- Argon2 work is bounded by two verification slots, a 30-second admission deadline and a bounded FIFO admission queue.
- Device claim attempts are limited to five per 60 seconds per hashed pairing code in a bounded process-local limiter; this limiter is not durable across process restart.
- Recovery-session retry markers are kept in core_metadata; existing tests cover retry history surviving login-counter reset and preserving live markers under capacity pressure.

These are not interchangeable limits. The device-claim limiter is process-local; do not claim restart durability or multi-instance enforcement.

**Disposition:** EVIDENCE_AVAILABLE for current local behavior; production/shared rate-limit policy and cross-instance enforcement remain OPEN under the authority/persistence decision.

### 5.4 Failure injection

Existing test_identity_api.py covers recovery receipt replay, retry-marker capacity and lockout-related cases. The current suite does not establish the full required failure-injection matrix for:
- crash/failure before and after recovery state commit;
- recovery completion racing with login, session renewal, enrollment and permission change;
- concurrent distinct recovery IDs;
- unavailable audit storage;
- notification obligation commit vs delivery failure;
- process restart at each recovery transition boundary.

Audit-unavailable and notification-delivery injection cannot be meaningfully completed until those boundaries exist.

**Disposition:** OPEN_EVIDENCE. Add deterministic fault hooks only within a separately scoped test/implementation task; do not change production runtime while documenting this matrix.

## 6. Policy-version invalidation

The v0.1 contract requires current policy checks and rejects stale-policy operations. Inspection of the current identity runtime did not find a persisted policy revision/version field or a consistent policy-version comparison at session, grant and operation commit boundaries.

Required contract semantics to carry forward:
1. a policy revision change invalidates any cached authorization result derived from the prior revision;
2. every protected operation is checked against the current policy at commit, not only at request preflight;
3. a stale client cache or session claim never preserves a revoked or narrowed grant;
4. the failure is explicit (POLICY_VERSION_MISMATCH) and does not create an effect or receipt.

The version representation, persistence, invalidation propagation and transaction mechanism are not selected here.

**Disposition:** OPEN_IMPLEMENTATION_GAP; mechanism remains unselected.

## 7. Authority epoch, fencing and transaction guarantees

No authority epoch, fencing token, multi-instance lease, serialization protocol, database isolation level or production transaction guarantee is selected by this document.

The current BEGIN IMMEDIATE SQLite behavior proves only local harness write serialization. It does not prove single-writer fencing across Mother Core instances, restart-safe authority epochs, cross-process uniqueness or production atomicity.

**Disposition:** OWNER_DECISION_REQUIRED — separate decision required before designing or implementing multi-instance authority/fencing and production transaction guarantees. Do not select PostgreSQL or infer a production database from the current harness.

## 8. Remaining OQ / OD disposition

| Item | Status | Notes |
|---|---|---|
| OQ-041-001 authority epoch / fencing | OWNER_DECISION_REQUIRED | Separate owner architecture decision; no mechanism selected. |
| OQ-041-002 24h delay / clock rollback | RESOLVED_BY_OWNER | 24h monotonic; restart resets to full 24h. |
| OQ-041-003 no-active-device evidence | RESOLVED_BY_OWNER | Recovery key + 24h; active device requires Ed25519 PoP. |
| OQ-041-004 policy-version invalidation | OPEN_IMPLEMENTATION_GAP | Contract semantics exist; current runtime lacks version enforcement. |
| OQ-041-005 audit unavailable | PRINCIPLE_FIXED / IMPLEMENTATION_OPEN | Fail closed; schema, retention/access, durable store and failure evidence incomplete. |
| OQ-041-006 notifications | OWNER POLICY RESOLVED / IMPLEMENTATION OPEN | Active devices must be notified; obligation/delivery system absent. |
| OQ-041-007 challenge storage/consumption | EVIDENCE_AVAILABLE / PRODUCTION OPEN | Harness has pairing/device challenge and owner-action-proof records; this is not a production persistence choice. |
| OQ-041-008 session token/verifier | EVIDENCE_AVAILABLE | 256-bit token, SHA-256 verifier storage; 12h owner / 15m device TTL. Absolute-expiry semantics still need reconciliation. |
| OQ-041-009 step-up proof | EVIDENCE_AVAILABLE / SCOPE OPEN | Exact device.revoke proof is specified above; do not generalize to all actions. |
| OQ-041-010 device key rotation | OPEN / SEPARATE IDENTITY WORK | Not closed by PRs #890–#893 or this assessment. |
| OQ-041-011 Android Ed25519 compatibility | EXISTING SCOPED OWNER DECISION | Do not touch Android anomaly or expand provider scope. |
| OQ-041-012 TLS pinning integration | OPEN / SEPARATE INTEGRATION | No certificate format or integration mechanism selected here. |
| OQ-041-013 backup/restore vs revoked identity | OPEN / DEFERRED | 047 remains paused until 041 completion. |
| OQ-041-014 local identity migration | OPEN / DEFERRED | 042 remains paused until 041 completion and separate persistence/authority decision. |
| OQ-041-015 Core Lite isolation evidence | RULE FIXED / EVIDENCE OPEN | Core Lite remains dev/test only; detailed isolation proof is not supplied here. |
| OD-041-001 ADR reference | REPOSITORY EVIDENCE RESOLVED | Actual ADR-0049 is Localization & Dynamic Layout, Proposed. No identity ADR-049 artifact was found in the ADR index. Do not treat ADR-0049 as identity authority; rely only on the accepted controlling ADRs already identified in v0.1 unless the owner supplies another exact artifact. |
| OD-041-002 implementation-ADR gate | PARTIALLY RESOLVED | Owner accepted provisional alternate review and authorized the four staged PRs. That authorization does not approve production architecture or close remaining OQs. |
| OD-041-003 disposition of OQ-041-001…015 | OPEN | This matrix classifies each item; unresolved owner decisions and proof gates remain open. |
| OD-041-004 recovery/session candidate values | PARTIALLY RESOLVED | Recovery 24h accepted. The seven-day session candidate is not accepted; current code TTLs are evidence, not a replacement owner policy. |

## 9. Next 041 work — ordered, independent subjects

1. **Audit policy decision packet:** settle retention durations and access roles; preserve fail-closed and redaction invariants. No storage implementation until authority/persistence is separately decided.
2. **Recovery race correction + tests:** enforce one pending recovery ID; same-ID retry idempotent; different-ID start conflicts; add deterministic competing-start and failure-injection tests.
3. **Notification obligation contract:** specify durable obligation fields, recipients, retry/ack/unavailable-device semantics and safe message content. Do not select delivery infrastructure.
4. **Identity contract successor:** reconcile token/session TTL and absolute-expiry semantics; specify policy-revision invalidation and exact step-up action matrix without selecting a persistence or fencing mechanism.
5. **Authority decision packet:** prepare options and consequences for epoch/fencing and transaction guarantees only after the separate owner decision.

Each implementation or documentation subject remains its own independent PR based on the then-current main. No stacked PRs.

## 10. Explicit non-claims

- 041 is not complete.
- DeepSeek review was not performed.
- No production database, persistence, authority, fencing, transaction, audit-storage or notification-delivery mechanism is selected.
- No code, schema, dependencies, migrations, runtime configuration, CI, branch protection, required-ci, Android anomaly, P0/P1/P2, CANDIDATE, GAP_CODE, RRS or Voice scope is changed.
- PR #899 remains Draft and is not authorized to merge.
- 047 and 042 remain paused until 041 is complete.


## 11. Current evidence delta — 2026-12-17 (supersedes earlier status where stated)

This section records later merged work. Earlier sections remain historical evidence and must not be read as the current implementation status where this section is more recent.

### 11.1 Merged work and precise effect

| PR | Merged result | What it closes | What it does not close |
|---|---|---|---|
| #903 | First-pending-recovery-ID semantics; same ID idempotent, distinct ID conflicts; API maps conflict to HTTP 409; restart re-anchors the full 24h delay | Concurrent-start implementation discrepancy in the Core Lite harness | Cross-instance serialization, production persistence, authority epoch or fencing |
| #904 | Audit event catalogue, bounded metadata allowlist, forbidden-data list, fail-closed and transaction-boundary semantics; explicit owner-decision list | Contract ambiguity for audit event shape and failure principle | Numeric retention, reader roles, export, legal hold/deletion, durable audit writer/store and failure injection |
| #905 | Notification obligation contract separated from delivery; idempotent per-source-event/per-recipient identity; safe message constraints; delivery state machine | Contract ambiguity between transition, obligation, delivery and acknowledgement | Recipient snapshot, channel, retry schedule, max attempts, expiry, revoked-device disposition, acknowledgement details, durable outbox/worker |
| #906 | Policy revision invalidation semantics and commit-time revalidation requirement; explicit mismatch/no-effect/no-receipt contract | Normative policy-version behavior | Revision representation, persistence, propagation, runtime enforcement and concurrent commit proof |
| #907 | Four deterministic recovery failure-injection tests: start insert rollback; completion rollback; restart after challenge; stable lost-response replay | These four Core Lite recovery fault/replay cases | Audit-store and notification-outbox fault injection; no such durable boundaries exist yet |

PR #902 (porcelain keys) and PR #900 (canonical flower mark) are design changes and do not close identity OQs. PR #899 remains Draft and frozen.

### 11.2 Current OQ disposition delta

| Item | Current disposition as of this delta |
|---|---|
| OQ-041-001 authority epoch / fencing | OWNER_DECISION_REQUIRED. No authority/fencing or production transaction mechanism selected. |
| OQ-041-004 policy-version invalidation | CONTRACT_SPECIFIED / IMPLEMENTATION_OPEN. PR #906 defines required semantics; no revision mechanism or commit-time runtime check is implemented. |
| OQ-041-005 audit | EVENT_SCHEMA_AND_FAIL_CLOSED_CONTRACT_SPECIFIED / OWNER_POLICY_AND_IMPLEMENTATION_OPEN. PR #904 does not select retention/access/export/legal hold or a durable store. |
| OQ-041-006 notifications | OBLIGATION_CONTRACT_SPECIFIED / DELIVERY_POLICY_AND_IMPLEMENTATION_OPEN. PR #905 does not select recipient snapshot, channel, retry/expiry or acknowledgement behavior. |
| OQ-041-010 device key rotation | OPEN / SEPARATE IDENTITY WORK. No closure evidence in PRs #903–#907. |
| OQ-041-012 TLS pinning | PARTIALLY IMPLEMENTED / ALIGNMENT AND ROTATION EVIDENCE OPEN. Pairing/session call sites apply leaf-certificate SHA-256 pinning; the current implementation differs from the OkHttp CertificatePinner component stated in the GLF-BLK-020 draft. See Issue #909 / PR #911 evidence assessment; do not infer completion. |
| OQ-041-013 backup/restore vs revoked identity | DEFERRED. PR #899 remains Draft; 047 stays paused until 041 is complete. |
| OQ-041-015 Core Lite isolation | RULE FIXED / RUNTIME ISOLATION EVIDENCE OPEN. ADR-0011 is accepted; source has loopback-only local control plane but also an optional non-loopback TLS Bridge listener. See Issue #908 / PR #910 evidence assessment; do not claim the discrepancy is resolved. |
| Recovery failure injection | PARTIALLY CLOSED. PR #907 covers four recovery fault/replay cases. Audit-store and notification-outbox injection remain blocked until the corresponding durable boundaries exist. |
| Concurrent recovery starts | CLOSED FOR CORE LITE HARNESS. PR #903 implements first-ID-wins, same-ID idempotency, distinct-ID conflict and restart re-anchor. No production/multi-instance claim. |

### 11.3 Owner decisions still required before closing audit and notification policy

These are actual owner decisions, not values to be inferred by implementation:

**Audit**
- Explicit retention duration for SECURITY, AUTHORITY, OPERATION and DELIVERY records.
- Reader roles and whether any named security-auditor role exists.
- Export policy: disabled, Owner-initiated redacted export, or another explicitly bounded policy.
- Legal-hold authority, release conditions, expiry interaction and deletion/purge semantics.

**Notification**
- Recipient snapshot: trusted devices at source-event commit, recovery-start snapshot carried through, or another precise rule.
- Delivery channel(s): authenticated polling/session, push, email, or an explicitly approved combination.
- Retry schedule, maximum attempts and terminal-failure behavior.
- Expiry/retention of unacknowledged obligations.
- Acknowledgement definition: authenticated receipt by exact Device identity versus application-level confirmation.
- Disposition when a recipient is revoked, offline, replaced or re-enrolled.

The PR #904 and #905 recommendations are proposals only. No owner approval of those specific values is recorded by those PRs. Until these decisions are made, the corresponding OQs remain open.

### 11.4 Remaining implementation/proof sequence

1. Reconcile Core Lite optional Bridge-listener discrepancy with ADR-0011; add focused config/middleware evidence only after the owner boundary is clear. No Android/Windows build.
2. Reconcile the TLS component and pin representation discrepancy; preserve the current source evidence and do not change dependencies or Android code without an explicit implementation task.
3. Implement policy revision in the Core Lite harness only after its revision semantics are accepted; prove stale-at-admission and changed-before-commit denial with no effect/receipt. Production atomicity and multi-instance tests remain deferred to the separate authority/persistence decision.
4. Implement a durable audit boundary only after the audit owner decisions and separate authority/persistence decision; then inject audit-store-unavailable and prove fail-closed/no-effect/no-receipt and redaction.
5. Implement notification obligation/outbox only after recipient/channel/retry/expiry/ack decisions and the separate authority/persistence decision; then inject obligation-write and delivery failures independently.
6. Continue separate identity work for device-key rotation and session absolute-expiry/step-up action-scope reconciliation.

### 11.5 Explicit current status

- 041 remains INCOMPLETE.
- DeepSeek control review remains NOT_PERFORMED; no architectural approval is claimed.
- PR #899 remains Draft and must not be merged without owner approval.
- 047 and 042 remain paused.
- SQLite remains only a Core Lite candidate. PostgreSQL, production persistence, authority epoch, fencing, multi-instance and transaction mechanisms are not selected.
- No forbidden scope, branch protection, required-ci configuration, P0/P1/P2, CANDIDATE, GAP_CODE, RRS, Voice, Android/Windows build or Android Ed25519 anomaly is changed by this assessment.


## 12. Current evidence delta — after merged PRs #910, #911 and #915

This section supersedes earlier statements that the corresponding evidence assessments were pending. These PRs are documentation-only evidence; they do not themselves implement the missing runtime mechanisms.

| PR | Merged evidence | Current OQ effect |
|---|---|---|
| #910 | Core Lite isolation assessment: local control plane is loopback-only; optional non-loopback TLS Bridge listener exists; candidate packager excludes DB/secrets/logs from the update archive | OQ-041-015 remains OPEN: ADR-0011's no-product-Bridge/no-production-Android-traffic rule is not reconciled with the optional listener |
| #911 | Android Bridge TLS pinning is called from pairing and session requests; leaf certificate SHA-256 pin parser/trust-manager tests exist | OQ-041-012 remains PARTIALLY_IMPLEMENTED: implementation uses HttpsURLConnection/custom X509TrustManager, unlike the OkHttp CertificatePinner component stated in GLF-BLK-020; chain, hostname handshake, backup pin and rotation evidence remain open |
| #915 | Device session bearer-token renewal is implemented with fresh proof under the existing public key; no in-place trusted-device public-key replacement endpoint/update was found | OQ-041-010 remains OPEN: session-token rotation is not device public-key rotation; owner contract and implementation remain required |

### 12.1 Remaining owner decisions — not inferred

**Audit OQ-041-005**
- Numeric retention for SECURITY, AUTHORITY, OPERATION and DELIVERY.
- Reader roles and access scope.
- Export policy.
- Legal-hold authority, release, deletion and purge behavior.

**Notification OQ-041-006**
- Recipient snapshot rule.
- Approved delivery channel(s).
- Retry schedule, maximum attempts and terminal-failure rule.
- Expiry/retention for unacknowledged obligations.
- Exact authenticated acknowledgement semantics.
- Handling of offline, revoked and re-enrolled recipients.

**Policy-version OQ-041-004**
- Revision representation and scope (global, per-Owner, per-resource or revision vector).
- Which transitions increment which revision.
- Eager invalidation versus commit-time compare or a combination.
- Operation admission binding and commit-time enforcement semantics under the eventual owner-approved transaction model.

**TLS OQ-041-012**
- Reconcile the current HttpsURLConnection/custom trust manager with the draft's OkHttp CertificatePinner direction.
- Explicit certificate-vs-SPKI pin representation.
- Intermediate-chain validation, backup pin/overlap, expiry and recovery.

**Core Lite OQ-041-015**
- Explicitly resolve whether the optional non-loopback Bridge listener is allowed in a dev/test-only profile or must be disabled.
- Prove no production client can authenticate to or silently fall back to Core Lite.

### 12.2 Failure-injection disposition

PR #907 closes four recovery-specific fault/replay cases in the Core Lite harness. Audit-store-unavailable and notification-obligation/outbox failure injection remain **BLOCKED BY NONEXISTENT IMPLEMENTATION BOUNDARIES**. They must be added after the audit writer/store and notification outbox are implemented under owner-approved policies and the separate persistence/authority decision. Do not invent fake in-memory stores and present them as durable evidence.

### 12.3 041 completion status

041 remains **INCOMPLETE**. The following are still not closed:
- audit owner policy and durable writer/store;
- notification recipient/delivery policy and durable outbox/acknowledgement;
- policy revision mechanism and runtime commit-time enforcement;
- audit-store and notification-outbox failure injection;
- device public-key rotation;
- TLS pinning component/representation/rotation alignment;
- Core Lite optional Bridge-listener isolation discrepancy;
- session absolute-expiry and generic step-up action-scope reconciliation;
- authority/persistence decision remains separate and unselected.

No work on 047 or 042 is authorized until 041 is complete. PR #899 remains Draft and frozen. SQLite remains a Core Lite candidate only; PostgreSQL, production persistence, authority epoch, fencing, multi-instance and production transaction guarantees remain unselected.


## 13. Core Lite isolation closure delta — PR #919

PR #919 is merged at `f2fd6546bd846c2e00bba0e80f7f3780662074b8`.

- OQ-041-015: **CLOSED FOR THE CORE LITE EXECUTABLE NETWORK-ISOLATION BOUNDARY**. The executable now binds only one validated loopback control socket; legacy non-loopback Bridge host/port/TLS configuration is disabled. The second TLS Bridge socket/server lifecycle is removed.
- Runtime tests prove legacy Bridge configuration cannot enable the listener and the entrypoint binds exactly one loopback socket. Core Lite wheel/unit tests, required-ci, policy-checks, Contract Compatibility and DCO passed. Android APK and Tauri native build jobs were skipped.
- Read-only inspection of Android `BridgePairingClient`, `BridgeConnectionStore` and `BridgeSessionClient` found that pairing/session requests use the explicit QR/saved Bridge URL; no automatic local Core Lite endpoint fallback was found in those inspected paths.
- The Android source still has a historical comment naming the Core Lite Bridge route. The server-hosted Mother Core must provide the compatible QR endpoint/API for Stage 1 pairing. No Android source or build was changed.
- This closure is limited to the Core Lite executable boundary. It is not a claim that server-hosted Mother Core deployment or end-to-end Android pairing rollout is complete.

All other 041 OQ/OD statuses remain as stated in the preceding sections unless explicitly superseded here. Audit and notification owner values remain unselected; TLS pinning implementation changes remain blocked by the current draft's explicit no-implementation authorization; device public-key rotation remains open pending its owner contract. PR #899 remains Draft; 047 and 042 remain paused.

## 14. Current evidence and Owner decision delta — 2026-12-17 (supersedes prior status statements)

This section is the controlling current-state summary. Sections 1–13 are retained as historical evidence; where they state that an Owner decision is still pending or that a merged implementation remains open, this dated delta supersedes that statement.

### 14.1 Merged implementation and evidence

| PR / Issue | Current result | Precise closure boundary |
|---|---|---|
| PR #907 | Merged recovery failure injection | Four Core Lite recovery fault/replay cases are covered. It does not provide audit-store or notification-outbox failure injection. |
| PR #919 and #922 | Merged Core Lite isolation | OQ-041-015 is CLOSED for the Core Lite executable loopback-only network boundary. No claim about production Mother Core deployment or end-to-end Android rollout. |
| PR #921 | Merged policy revision enforcement | OQ-041-004 is CLOSED for the Core Lite dev/test harness: policy revision is captured at operation admission and checked at commit, with explicit mismatch handling and regression coverage. |
| Issue #920 | Closed as completed | Tracks the implementation delivered by PR #921. |
| PR #923 | Merged six Owner decision packets | The six policy directions below are now recorded. This is policy/contract closure only; it does not mean their runtime implementation or proof is complete. |

### 14.2 Current OQ disposition

| Item | Current status |
|---|---|
| OQ-041-001 authority epoch / fencing | OWNER_DECISION_REQUIRED. No authority epoch, fencing, multi-instance lease, production transaction or PostgreSQL decision is made. |
| OQ-041-002 recovery delay / clock rollback | RESOLVED_BY_OWNER and implemented for the Core Lite recovery path: 24h monotonic delay; restart re-anchors a full 24h. |
| OQ-041-003 no-active-device recovery evidence | RESOLVED_BY_OWNER and implemented in the Core Lite path: recovery key + 24h; active trusted device requires Ed25519 PoP. |
| OQ-041-004 policy-version invalidation | CLOSED_FOR_CORE_LITE by PR #921; Issue #920 closed. Production/multi-instance guarantees remain outside scope. |
| OQ-041-005 audit | OWNER_POLICY_DECIDED / IMPLEMENTATION_OPEN. PR #923 records SECURITY 365d, AUTHORITY 7y, OPERATION 365d, DELIVERY 90d; Owner-only legal hold; Owner + read-only Security Auditor; Owner-only redacted export. Retention periods require jurisdiction/legal validation. Durable writer/store, access enforcement, export and failure injection remain open. |
| OQ-041-006 notifications | OWNER_POLICY_DECIDED / IMPLEMENTATION_OPEN. PR #923 records per-event recipient snapshot, authenticated Mother Core polling only, exponential backoff with full jitter, 7d expiry and separate delivery/application acknowledgement. Durable obligation/outbox, polling and failure injection remain open. |
| OQ-041-007 challenge storage/consumption | CORE_LITE_EVIDENCE_AVAILABLE / PRODUCTION OPEN. No production persistence or transaction claim. |
| OQ-041-008 session absolute expiry | OWNER_POLICY_DECIDED / IMPLEMENTATION_OPEN. Hard seven-day absolute ceiling for Owner and Device session families; renewal cannot extend the family deadline. Existing 12h Owner and 15m Device TTLs remain distinct current TTLs. |
| OQ-041-009 generic step-up | OWNER_MODEL_DECIDED / ACTION_REGISTER_OPEN. Risk-tiered matrix selected. Exact action-to-tier mapping and per-action proof factors, freshness, TTL and replay rules remain to be inventoried and accepted before generic implementation. Existing device.revoke proof remains scoped only to that action. |
| OQ-041-010 device public-key rotation | OWNER_PLANNED_ROTATION_POLICY_DECIDED / IMPLEMENTATION_OPEN. Preserve Device ID; old-key + new-key proof; 24h transition; revoke sessions at commit; preserve grants except critical grants require reapproval. Lost/compromised-old-key exception remains unresolved and must fail closed; no bypass is inferred. |
| OQ-041-011 Android Ed25519 compatibility | EXISTING_SCOPED_OWNER_DECISION. Protected anomaly; do not touch or expand provider scope. |
| OQ-041-012 TLS pinning | OWNER_DIRECTION_DECIDED / ANDROID_IMPLEMENTATION_AND_HANDSHAKE_PROOF_OPEN. OkHttp CertificatePinner, SPKI SHA-256, current + backup pin, normal chain validation and hostname verification. Existing custom leaf-certificate pinning is not yet migrated. |
| OQ-041-013 backup/restore vs revoked identity | DEFERRED. PR #899 remains Draft; 047 remains paused. |
| OQ-041-014 local identity migration | DEFERRED. 042 remains paused. |
| OQ-041-015 Core Lite isolation | CLOSED_FOR_CORE_LITE_EXECUTABLE_LOOPBACK_BOUNDARY by PR #919/#922 only. |

### 14.3 Owner decisions recorded by PR #923

The following are now accepted policy inputs and must not be presented as undecided:

- **Audit:** retention model B with the proposed numeric periods above; legal hold A; readers option 2; export option 2.
- **Notifications:** recipient snapshot A; channel A; retry B; expiry B (7 days); acknowledgement C.
- **Device key rotation:** stable Device ID; old + new key proof; 24-hour transition; revoke sessions at commit; preserve permissions except critical permissions require reapproval.
- **TLS:** OkHttp CertificatePinner; SPKI; current + backup pin; chain + hostname + pinning.
- **Session expiry:** hard seven-day absolute ceiling; renewal does not extend it.
- **Generic step-up:** risk matrix option C.

The six packet files are the detailed normative planning records. Unspecified sub-details remain open only where the packets explicitly say so; do not silently infer them.

### 14.4 Next independent 041 work — planned sequence, no stacked PRs

1. **Session absolute expiry — Core Lite implementation task.** Add family-bound absolute expiry for Owner and Device sessions; preserve the original deadline across owner-session extension and device-token replacement; prove expiry at admission, renewal, status and protected-operation boundaries. Keep current 12h/15m TTLs separate. Core Lite only.
2. **Step-up action register — documentation task.** Inventory actual privileged actions and propose risk tiers/proof requirements individually. Do not implement a generic framework until the action register is accepted.
3. **Device public-key rotation — Core Lite planned-path task.** Implement only the approved old-key + new-key planned rotation path, with 24h pending transition, stable Device ID, commit-time session revocation and critical-grant reapproval. Missing/compromised old key must fail closed; no recovery bypass. Critical-grant classification must be derived from the existing permission catalogue/action register.
4. **Audit writer/store — Core Lite candidate task.** Implement the accepted audit policy in the dev/test harness only, using existing local transaction primitives as a candidate; add fail-closed/no-effect/no-receipt and redaction tests. Do not claim production durability or select production persistence.
5. **Notification obligation/outbox — Core Lite candidate task.** Implement the accepted immutable recipient snapshot, poll-only delivery, retry, seven-day expiry and two acknowledgement states in a separate task. Add obligation-write/delivery failure injection. No push/email provider.
6. **TLS pinning — isolated Android source task.** Migrate pairing/session requests to OkHttp CertificatePinner with SPKI current/backup pins and handshake-level proof. Do not touch the Android Ed25519 anomaly. Android/Windows builds remain outside the current instruction boundary; do not run or modify those build lanes.

Each item must be an independent task/PR based on then-current main. No stacked PRs. Audit/outbox production transaction guarantees and all multi-instance semantics remain deferred to the separate authority/persistence decision.

### 14.5 Explicit current boundaries

- 041 remains INCOMPLETE.
- DeepSeek control review remains NOT_PERFORMED; no architectural approval is claimed.
- PR #899 remains Draft and must not be merged without explicit Owner approval.
- 047 and 042 remain paused until 041 is complete.
- SQLite remains a Core Lite candidate only. PostgreSQL, production persistence, authority epoch, fencing, multi-instance and production transaction mechanisms are not selected.
- Do not touch #668, #402, #64, #77, #66, the Android Ed25519 anomaly, P0/P1/P2, CANDIDATE, GAP_CODE, branch protection, required-ci, RRS, Voice or Android/Windows build lanes.


## 15. Controlling evidence delta — 2026-12-17 (after PRs #931, #935, #936 and #939)

This section is the current controlling status for the evidence listed below. Earlier sections remain historical; this delta supersedes stale statements that the corresponding Owner decisions or Core Lite writer work are still wholly pending.

### 15.1 Merged Core Lite implementation and evidence

| PR | Result | Closure boundary |
|---|---|---|
| #925 | Session absolute expiry implemented and merged | Core Lite Owner/Device session-family hard seven-day absolute ceiling; renewal does not extend the family deadline. No production persistence claim. |
| #931 | Append-only Audit writer merged | Core Lite SQLite candidate only: bounded metadata allowlist, append-only table guards, Owner-selected retention deadlines and Owner-only legal-hold placement. Does not implement reader grants, read/export, legal-hold release, controlled purge or audit failure injection. |
| #935 | Step-up proof-gap register merged | Route/action proof gaps are documented; no generic step-up contract or tier assignment is accepted by this evidence alone. |
| #936 | Audit/Notifications failure matrix merged | Test design only. It is not failure-injection implementation or passing failure evidence. |
| #939 | Step-up API route inventory reconciliation merged | Additional setup, Device session proof/renewal/logout and internal Bridge routes are inventoried and marked UNCLASSIFIED. No R0–R3 or proof decision was inferred. |
| #934 | Clock/deadline candidate memo merged | Candidate evidence only. No authoritative clock, skew policy, persistence or deadline source is selected. |

### 15.2 Active independent implementation PRs

| PR | Current scope | Status and gate |
|---|---|---|
| #932 | Core Lite notification recipient snapshot, polling outbox, retry/expiry and separate delivery/ACK | Open; current head includes repeated-ACK idempotency alignment and rejection of naive timestamps. Required CI is running. Do not call Notifications complete. |
| #937 | Audit append storage-failure and sensitive-metadata failure-injection tests | Open; required Core Lite tests are running. No failure evidence is accepted until the required checks pass and the PR is merged. |
| #940 | Core Lite Owner/Security Auditor read access and Owner-only bounded redacted export | Open; required Core Lite tests and policy checks are running. Internal service primitive only; authenticated caller integration remains outside this task. |

### 15.3 Current OQ disposition corrections

- **OQ-041-005 Audit:** OWNER POLICY DECIDED; CORE LITE WRITER MERGED; ACCESS/EXPORT AND FAILURE PROOF OPEN. PR #931 closes only the writer boundary. PR #940 is the active access/export implementation; PR #937 is the active append-failure/redaction test task. Legal-hold release, selector completeness, controlled purge and complete audit-of-audit remain open. No production audit durability or protected-state transaction coupling is claimed.
- **OQ-041-006 Notifications:** OWNER POLICY DECIDED; CORE LITE OUTBOX IMPLEMENTATION OPEN. PR #932 remains under required CI. PR #936 is only the test matrix; notification failure-injection implementation is still outstanding and must be based on the final merged outbox source.
- **OQ-041-008 Session absolute expiry:** CLOSED FOR CORE LITE by PR #925. Production authority/persistence semantics remain outside the selected scope.
- **OQ-041-009 Generic step-up:** OWNER MODEL DECIDED; ACTION REGISTER STILL CANDIDATE. PRs #926, #935 and #939 provide candidate and route evidence only. The action-to-tier map, proof factors, freshness, TTL/replay requirements and critical-permission classification remain unaccepted; no generic runtime may be inferred.
- **OQ-041-010 Device public-key rotation:** OWNER ROTATION POLICY DECIDED; IMPLEMENTATION BLOCKED. PR #930 is a plan only. Do not implement until the authority/persistence/commit-boundary contract is resolved. Preserve stable Device ID, old+new proof, 24-hour transition, commit-time session revocation and critical-grant reapproval. Lost/compromised old-key path remains fail-closed with no bypass.
- **OQ-041-012 TLS pinning:** OWNER DIRECTION DECIDED; SOURCE IMPLEMENTATION BLOCKED. PR #933 is a plan only; PR #929 was closed and is not implementation evidence. Actual authenticated current and backup SPKI pin values are not available in the repository evidence, and the Android build prohibition remains. Do not invent pins, change trust managers, change CI, or run Android/Windows builds.
- **OQ-041-001 authority/fencing/production persistence:** REMAINS UNRESOLVED AND UNSELECTED. No PostgreSQL or other production database, authority epoch, fencing or multi-instance mechanism is chosen.

### 15.4 Next work after active PRs

1. Merge #932 only after required-ci and all required checks pass at an unchanged head SHA; then create one independent Notifications failure-injection test PR from the merged source.
2. Merge #937 and #940 only after their required checks pass; then implement the remaining bounded Audit hold lifecycle/purge evidence as a separate task, without production purge or durability claims.
3. Reconcile any remaining Audit selector/hold lifecycle details against the accepted Owner packet before changing code.
4. Keep device key rotation blocked until its separately required authority/persistence/commit-boundary contract is resolved.
5. Keep Android TLS source migration blocked until authenticated current+backup SPKI values and an allowed source-validation path exist. Do not start an Android build.
6. Continue step-up evidence only as route/action inventory until the Owner accepts each action's tier and proof contract.

### 15.5 Completion boundary

**041 remains INCOMPLETE.** The current work closes several Core Lite implementation and evidence slices but does not close the unresolved authority/fencing decision, device public-key rotation, TLS pin provisioning/source validation, generic step-up proof contract, remaining Audit lifecycle/failure evidence or Notifications failure-injection evidence.

PR #899 remains Draft and frozen. 047 and 042 remain paused; 047 must not start before 041 is complete. SQLite remains a Core Lite candidate only. PostgreSQL, production persistence, authority epoch, fencing, multi-instance semantics and production transaction guarantees remain unselected. All protected paths and build prohibitions remain untouched.


## 16. Controlling evidence delta — 2026-12-17 (after PR #942)

This section supersedes only the stale PR references and work-state details in section 15. Earlier sections remain historical.

### 16.1 Newly merged evidence

- **PR #942 — Device key-rotation Core Lite evidence memo:** merged. It maps the current `trusted_devices`, Device session/challenge and grant records, plus the existing local `revoke_device` transaction. It confirms that public-key rotation state, dual-key proof, 24-hour transition state and a rotation commit path are not present in the current source. This is evidence, not implementation.
- **PR #942 does not unblock rotation.** The transition operation allowlist, critical permission classification and authority/persistence/commit-boundary contract remain unresolved. No production database, authority epoch, fencing or multi-instance mechanism is selected.

### 16.2 Active implementation PRs — current

| PR | Scope | Current disposition |
|---|---|---|
| #932 | Core Lite notification outbox and polling | Open; current head adds UTC normalization, naive timestamp rejection, fixed 7-day expiry evidence, full-jitter lower/upper bound and six-hour cap tests. Required CI is running. |
| #937 | Audit append failure-injection tests | Open; current head covers injected INSERT failure, no persisted row, no sensitive metadata echo and recovery after removing the injected failure. Required CI is running. |
| #944 | Audit reader grants and redacted export | Open; adapts the merged AuditJournal. Adds Owner-managed Security Auditor grants/revocation, Owner + active Auditor read access, Owner-only bounded redacted export and access/export audit events. Required CI is running. It remains a Core Lite internal service primitive; no HTTP authentication integration or production persistence claim. |

The previous #940/#943 attempts are closed and superseded. They are not completion evidence; #944 is the active replacement.

### 16.3 Remaining Core Lite Audit/Notifications work

- Audit legal-hold release remains Owner-only and not yet implemented as a lifecycle operation.
- Audit selector completeness (record class, time range and opaque object reference), controlled Core Lite purge behavior and exact expiry/hold interaction still require implementation and tests.
- Audit failure injection is represented by #937, but not complete until merged with all required checks green.
- Audit reader/export is represented by #944, but not complete until merged with all required checks green.
- Notifications outbox is represented by #932, but failure-injection tests remain a separate follow-up after the outbox source is merged and reconciled against #936.
- Neither Audit nor Notifications is integrated into all protected identity/source transitions yet. No production transaction coupling, durable guarantee or no-success-receipt guarantee is claimed beyond the exact Core Lite tests that eventually pass.

### 16.4 Remaining hard gates

1. **OQ-041-001 authority/fencing/production persistence:** unresolved and unselected. Do not choose PostgreSQL or any replacement.
2. **OQ-041-009 generic step-up:** action register and route inventory remain candidate/evidence only. Per-action tiers, factors, freshness, TTL/replay and critical permission classification require explicit acceptance; do not infer them.
3. **OQ-041-010 Device key rotation:** policy decided, implementation blocked by the transition allowlist and authority/persistence/commit-boundary contract. Lost/compromised old-key path remains fail-closed.
4. **OQ-041-012 TLS pinning:** Owner direction and plan exist, but authenticated current+backup SPKI values and an allowed Android source-validation path are absent. Do not invent pins or run Android/Windows builds.
5. **OQ-041-013 backup/restore:** PR #899 remains Draft; no merge without explicit Owner approval.

### 16.5 Completion boundary

**041 remains INCOMPLETE.** The active Core Lite PRs are necessary but not sufficient. After they merge, continue independent failure-injection, Audit hold/purge lifecycle and source-transition integration tasks. Keep device key rotation, TLS and generic step-up blocked until their exact prerequisites are resolved. Do not start 047 or 042. Keep all protected paths, Android Ed25519 anomaly and build prohibitions untouched.


## 17. Controlling evidence delta — 2026-12-17 (after PR #946)

This section supersedes stale active-PR references in sections 15–16. Earlier sections remain historical.

### 17.1 Newly merged source evidence

**PR #946 — Identity source-transition inventory:** merged. It confirms that the existing local `identity_events`, `device_session_events` and grant-event tables are distinct from the new AuditJournal and NotificationOutbox helpers. The inspected `identity.py`, `identity_api.py` and `bridge_certificates.py` contain no direct AuditJournal or NotificationOutbox calls. The memo is source inventory only; it does not integrate or atomically couple those helpers to protected transitions.

### 17.2 Active implementation PRs

| PR | Scope | Current status |
|---|---|---|
| #932 | Core Lite notification outbox | Open; current head tests immutable event-time snapshot, repeated ACK, timezone-aware timestamps, seven-day expiry and full-jitter bounds/cap. Required CI is running. |
| #937 | Core Lite Audit append failure-injection tests | Open; current head tests repeated storage failure, no persisted event, no metadata echo and recovery after removing the injected failure. Required CI is running. |
| #947 | Core Lite Audit access/export | Open; adapts AuditJournal with Owner-managed Security Auditor grants, Owner + active Auditor read access, Owner-only bounded redacted export and access/export audit events. Required checks are running. The previous #940/#943/#944 attempts are closed/superseded and are not completion evidence. |

### 17.3 Remaining work after these helpers merge

1. Implement separate Audit failure-injection and Notifications failure-injection tasks against the final merged source; #937 covers the Audit append failure slice, while notification failure tests must follow #932 merge.
2. Implement Audit legal-hold release, selector completeness and controlled Core Lite purge/expiry behavior as a separate task. Do not claim production purge or durable retention.
3. Integrate AuditJournal and NotificationOutbox into protected IdentityStore source transitions through independent Core Lite tasks. Existing identity event rows are not a substitute for Audit or notification obligations. Each integration must specify its accepted event identity, metadata, recipient snapshot and no-effect/no-success-receipt behavior.
4. Keep source-transition integration local to the Core Lite caller-owned SQLite transaction; do not generalize to production authority or transaction guarantees.

### 17.4 Unchanged hard gates

- OQ-041-001 authority/fencing/production persistence remains unresolved and unselected.
- OQ-041-009 generic step-up remains a candidate action/proof register; no generic runtime until the Owner accepts per-action tiers and proof contracts.
- OQ-041-010 Device key rotation remains blocked by transition allowlist and authority/persistence/commit-boundary requirements; lost/compromised old-key path remains fail-closed.
- OQ-041-012 TLS pinning remains blocked by authenticated current+backup SPKI values and an allowed Android source-validation path. Do not invent pins or run Android/Windows builds.
- PR #899 remains Draft; 047 and 042 remain paused.

**041 remains INCOMPLETE.** The source inventory clarifies integration work but does not implement it. Do not start 047 before 041 is complete. SQLite remains a Core Lite candidate only; no PostgreSQL, authority epoch, fencing, multi-instance or production transaction mechanism is selected. All protected paths and build prohibitions remain untouched.


## 18. Controlling evidence delta — 2026-12-17 (after Audit and Identity integration merges)

This section supersedes stale active-PR references in sections 15–17. Earlier sections remain historical.

### 18.1 Newly merged implementation

| PR | Scope | Evidence now in main |
|---|---|---|
| #958 | Core Lite legal-hold selector validation and Owner-only release | Bounded selectors, UTC range normalization, idempotent release and AUTHORITY release event; purge remained disabled in that PR |
| #959 | Device claim/approval/grant/revoke Audit integration | SECURITY claim and AUTHORITY Owner trust/grant/revoke events in existing Core Lite transactions; failure rollback tests |
| #964 | Owner recovery Audit + Notifications integration | First start and successful completion events/recipient snapshots in the same Core Lite transaction; resume/completion replay idempotency and failure injection |
| #965 | Device session Audit integration | SECURITY issue/renew/self-revoke events in existing Core Lite transactions; issue failure leaves challenge/session unchanged |
| #967 | Audit reader/export policy | Owner-managed Security Auditor grants, Owner + active Auditor read, Owner-only bounded redacted export and access events |

Also merged in this cycle: #932 NotificationOutbox, #937 Audit append failure tests, #946 source-transition inventory, #948 residual-status delta, #952 Owner authentication inventory, #953 Bridge TLS cross-store boundary, #954 notification gap register, #956 correction to the accepted notification recipient rules, #960 clock/deadline inventory and #963 recovery integration contract.

### 18.2 Active implementation PRs

| PR | Scope | Current disposition |
|---|---|---|
| #961 | Notification outbox snapshot failure injection | Open; latest tests include recipient insert rollback, no-recipient snapshot immutability and exact Device revocation scoping. Required checks running. |
| #962 | Authenticated Device notification poll/ACK API | Open; latest source binds poll/ACK to the authenticated Device session on one transaction and ignores caller-supplied Device IDs. Required checks running. |
| #966 | Owner bootstrap/login/Desktop commit/logout Audit integration | Open; setup/login/logout fail closed on Audit append failure; Desktop login is audited only at handoff commit. Required checks running. |
| #968 | Core Lite Audit retention purge | Open; implements bounded purge with active legal-hold matching, savepoint rollback and audit-of-audit event. Required checks running. |

### 18.3 Remaining implementation after active PRs

1. Complete Core Lite Audit purge and notification failure/API tests only after all required checks pass.
2. Review whether Owner session Audit integration needs any additional source transitions after #966 merges.
3. Keep Bridge TLS Audit integration blocked until an explicit cross-store failure/reconciliation contract is accepted; the filesystem manifest and SQLite Audit append are not one atomic transaction.
4. Reconcile final Audit/Notifications readiness against source-transition integration and failure evidence; do not mark the subsystems ready merely because helpers exist.

### 18.4 Unchanged hard gates

- OQ-041-001 authority/fencing/production persistence remains unresolved and unselected.
- OQ-041-009 generic step-up remains candidate/evidence only; no generic runtime until per-action tiers and proof requirements are accepted.
- OQ-041-010 Device key rotation remains blocked by transition allowlist and authority/persistence/commit-boundary requirements; lost/compromised old-key path remains fail-closed.
- OQ-041-012 TLS pinning remains blocked by authenticated current+backup SPKI values and an allowed Android source-validation path. Do not invent pins or run Android/Windows builds.
- PR #899 remains Draft; no merge without explicit Owner approval.
- Production backup/restore, authority epoch, fencing, multi-instance semantics and PostgreSQL remain unselected.

**041 remains INCOMPLETE.** The implementable Core Lite audit and notification slices have materially advanced, but active PRs and the explicit Owner hard gates remain open. Do not start 047 or 042. SQLite remains a Core Lite dev/test candidate only; no production durability or transaction guarantee is claimed.


## 19. Controlling evidence delta — 2026-12-17 (after merge wave #966–#980)

This section supersedes active-work references in sections 15–18.

### Newly merged implementation/evidence

- #961 — Notification snapshot failure injection, including rollback of source marker, snapshot marker and partial recipient rows.
- #966 — Owner bootstrap, password login, desktop login commit and logout Audit events with fail-closed tests.
- #972 — Generic step-up Owner acceptance packet; candidate-only, no runtime authorization.
- #973 — Device key rotation implementation gates; policy remains accepted, implementation remains blocked.
- #974 — Exact current/backup SPKI pin material readiness packet; no pins fabricated.
- #975 — Notification revocation terminal-state reconciliation evidence.
- #976 — Bridge TLS filesystem/SQLite Audit boundary evidence; no false atomicity claim.
- #979 — Authenticated Device notification poll/ACK, exact session-bound Device identity and response-safe retry behavior.
- #980 — Regression tests for all Owner-approved Audit retention periods.
- #958/#959/#964/#965/#967/#932/#937/#949 remain merged as previously recorded.

### Active Core Lite PRs at this snapshot

| PR | Scope | Current state |
|---|---|---|
| #970 | Audit retention purge with legal holds | Open; fixing/rerunning Core Lite test suite after a missing test import was found. |
| #978 | Audit reader/export failure injection | Open; current revision uses SQLite trigger-based failures; required checks running. |
| #982 | Device revocation reconciles existing notification obligations | Open; task contract corrected on a fresh successor branch; required checks running. |
| #983 | Hash event IDs in Owner Audit exports to prevent embedded session-ref leakage | Open; required checks running. |

Earlier #962 and #977/#981 attempts are closed/superseded and are not completion evidence.

### Remaining hard gates and explicit non-decisions

1. OQ-041-001 authority/fencing/production persistence remains unresolved and unselected.
2. OQ-041-009 generic step-up has a candidate acceptance packet, but no per-action tier/factor/freshness/TTL/replay/critical-permission map is accepted; no runtime may be inferred.
3. OQ-041-010 Device key rotation policy is fixed, but transition allowlist and authority/persistence/commit boundary remain unresolved; lost-old-key path remains fail-closed.
4. OQ-041-012 TLS pinning direction is fixed, but authenticated current+backup SPKI pins, canonical hostname and permitted Android source-validation path remain absent.
5. Bridge TLS Audit integration remains blocked by filesystem/SQLite cross-resource commit and crash-reconciliation semantics.
6. Notification source mapping is accepted for Owner recovery start/completion only; no additional event families are promoted without an accepted mapping. Device revocation reconciliation is a separate cleanup of already-snapshotted obligations, not a new notification source.
7. PR #899 remains Draft; no backup/restore approval or completion claim.

**041 remains INCOMPLETE.** Finish #970/#978/#982/#983 with required checks green and unchanged heads. Do not start 047 or 042. SQLite remains Core Lite-only; do not select PostgreSQL, authority epoch, fencing, multi-instance or production transaction semantics. Protected paths, Android Ed25519 anomaly and Android/Windows build prohibitions remain untouched.

## 20. Controlling evidence delta — 2026-12-17 (after implementation wave #970–#986)

This section supersedes the stale active-PR table in section 19. Earlier sections remain historical.

### 20.1 Newly merged implementation and evidence

- **#970** — Core Lite Audit retention purge with active legal-hold matching and failure rollback.
- **#982** — Device revocation reconciles only the revoked Device's existing notification obligations; no redirection or new notification source.
- **#983** — Owner Audit export pseudonymizes event IDs that embed approved sensitive references.
- **#986** — source-grounded route-level Owner proof guard inventory.
- **#978** — Audit reader/export access-journal failure evidence.
- Previously merged #932/#937/#958/#959/#961/#964/#965/#966/#967/#979 remain part of the implementation baseline.

These are Core Lite/source evidence only. They do not establish production durability, authority, fencing, cross-resource atomicity or production retention guarantees.

### 20.2 Current open 041 PRs

| PR | Scope | Current disposition |
|---|---|---|
| #988 | Bridge TLS filesystem/Audit reconciliation candidate protocol | Open; documentation-only, required checks pending |
| #989 | Per-action generic step-up acceptance worksheet | Open; documentation-only, required checks pending |

The former #987 status attempt was closed because its active-PR list became stale after the merge wave. It is not completion evidence.

### 20.3 Remaining implementation/acceptance gates

1. **Bridge TLS Audit integration:** #988 describes a Core Lite candidate saga; runtime integration remains blocked until its cross-resource recovery contract is reviewed and implemented with failure injection. Filesystem and SQLite do not share an atomic transaction.
2. **Generic step-up:** #989 lists route-level current guards and unaccepted fields. No generic runtime until per-action tiers, factors, freshness, TTL, replay/binding and critical-permission classifications are explicitly accepted.
3. **Device key rotation:** Owner policy is fixed; operation allowlist and authority/persistence/commit boundary remain unresolved. Lost/compromised old-key path stays fail-closed.
4. **Android TLS pinning:** OkHttp/SPKI direction is fixed, but authenticated current and backup SPKI values, canonical production hostname/provenance and a permitted Android source-validation path remain absent. Existing source still uses a custom leaf-certificate TrustManager and does not satisfy the selected direction.
5. **Production authority/fencing/persistence:** unresolved and unselected. SQLite remains Core Lite only.
6. **Backup/restore:** #899 remains Draft; no approval or completion claim.

**041 remains INCOMPLETE.** Do not start 047 or 042. Do not choose PostgreSQL, production authority, authority epochs, fencing or multi-instance semantics. Protected paths, Android Ed25519 anomaly and Android/Windows build prohibitions remain untouched.


## 21. Controlling evidence delta — 2026-12-17 (after PR #989)

**PR #989 — per-action generic step-up acceptance worksheet — merged.** It is a source-grounded worksheet only. It explicitly leaves every action's tier, factor, freshness, TTL, binding/replay semantics and critical-permission classification undecided. It does not authorize or implement generic step-up.

Current active 041 implementation/evidence work:
- **#988** — Bridge TLS filesystem/Audit reconciliation candidate protocol; documentation-only. Its first PR Gate failed because the initial commit had trailing whitespace; a corrected head is under revalidation. Do not merge until required-ci passes on the exact current SHA.
- **#991** — checked Owner authentication failures as SECURITY Audit events in the same Core Lite transaction; source and regression tests are under CI.

All prior merged work remains as recorded in section 20. Device key rotation, authenticated SPKI pin material, Bridge TLS runtime reconciliation, generic step-up acceptance and production authority/fencing/persistence remain open. 041 remains INCOMPLETE; 047 and 042 remain paused.


## 23. Controlling evidence delta — 2026-12-17 (after PR #993)

**PR #993 — Android OkHttp source/dependency readiness inventory — merged.** It confirms by static inspection that current pairing/session call sites still use the custom leaf-certificate TrustManager and that the Android app's direct build declaration, version catalog and lockfile contain no OkHttp/Okio entry. It does not add dependencies or change Android source.

Current active 041 implementation:
- **#995** — checked Owner authentication failures as SECURITY Audit events in the same Core Lite transaction. Policy validation and Contract Compatibility passed; Core Lite unit tests are still running. Merge only after all required checks pass on an unchanged head.

The earlier #993 attempt is merged; #996 was closed as a stale status attempt. The current evidence still does not provide authenticated current/backup SPKI pins, canonical production hostname, approved OkHttp version or a permitted Android source-validation path.

**041 remains INCOMPLETE.** Bridge TLS runtime reconciliation, generic step-up per-action acceptance, Device key-rotation transition allowlist/commit boundary and production authority/fencing/persistence remain unresolved. #899 remains Draft; 047 and 042 remain paused.


## 24. Controlling evidence delta — 2026-12-17 (after PR #998)

**PR #998 — Owner Desktop login handoff Audit gap inventory — merged.** It distinguishes malformed/untrusted requests from validated handoff expiry/supersession paths that revoke a staged Owner session or consume pending state. Candidate event names/reason codes are evidence only; no new event catalogue was accepted or implemented.

**PR #1000 — Owner authentication failure Audit integration — open.** Successor to #995, which passed the Core Lite test suite after fixing the module-local `AuditJournal` import shadowing but could not pass `required-ci` because its tested merge commit no longer matched the live `main` base. #1000 is rebased on current `main`; its required checks are running. The earlier test failure is fixed, but #1000 must independently pass the full suite and required-ci on its unchanged head before merge.

All other gates remain as recorded in section 23. 041 remains INCOMPLETE; 047 and 042 remain paused.


## 25. Controlling evidence delta — 2026-12-17 (after PRs #910, #911, #915, #925 and current work)

This section records merged evidence and current independent work. Earlier sections remain historical where explicitly superseded below.

### 25.1 Newly merged source assessments and runtime evidence

- **#910 — Core Lite isolation assessment:** confirms ADR-0011's dev/test-only boundary and records the earlier optional non-loopback Bridge-listener discrepancy. The assessment is documentation-only and does not itself close the runtime discrepancy.
- **#911 — Android Bridge TLS pinning assessment:** confirms pairing and session call sites use leaf-certificate SHA-256 pinning through a custom trust manager; this is not SPKI pinning or the draft's OkHttp CertificatePinner path. Chain validation, handshake hostname evidence and backup-pin rotation remain open.
- **#915 — Device public-key rotation assessment:** confirms session bearer-token renewal uses the existing device public key; no in-place trusted-device public-key rotation path was found. OQ-041-010 remains open.
- **#921 — Core Lite policy revision binding:** merged. Schema v22 stores a monotonic harness revision; authorization-relevant Owner/device/grant changes advance it, operations capture it at admission and revalidate it inside the local write transaction before invoking a handler, and stale operations are quarantined without a success receipt. This closes the Core Lite implementation slice only; it does not select production persistence, authority or cross-instance enforcement.
- **#994 — Bridge TLS filesystem/Audit reconciliation candidate protocol:** merged as documentation only. It specifies operation identity, intent/completion/failure phases, compensation, crash windows and fail-closed reconciliation for the Core Lite candidate. It does not implement runtime integration or claim filesystem/SQLite atomicity; the cross-resource runtime gate remains open.
- **#925 — seven-day session absolute-expiry Core Lite change:** merged. This is Core Lite implementation evidence only; it does not establish production clock rollback resistance, production persistence, authority or multi-instance fencing.

### 25.2 Current independent PRs

| PR | Scope | Current disposition |
|---|---|---|
| #1000 | Owner authentication failure Audit integration | Closed/superseded after reuse-first validation rejected the rewritten branch history; no implementation merge is claimed. Replacement #1005 preserves the task-only preflight commit in history. |
| #1001 | Offline SPKI pin derivation utility | Merged after #1004. DCO and PR Gate passed; policy checks ran Python unit/regression tests while Android APK, Core Lite wheel and Tauri native build jobs were skipped. The utility does not supply authenticated pin values or integrate Android TLS. |
| #1004 | Python-only CI scope for the offline SPKI CLI | Merged; exact-path classifier rule and regression test now select Python tests only while preserving fail-closed behavior for other unknown scripts. |
| #994 | Bridge TLS filesystem/Audit reconciliation candidate protocol | Merged as documentation-only; #988 was closed/superseded. Runtime integration and crash-reconciliation tests remain open. |
| #1005 | Owner authentication failure Audit integration | Merged; Core Lite tests, wheel build, DCO, Contract Compatibility and required-ci passed. |
| #1007 | Strict single-certificate PEM input for the offline SPKI utility | Rebased on current main at head 16581e57af6db5a2e4173a877c389ce6d20bd22f; Python-only regression task, checks rerunning. Rejects PEM bundles and trailing non-whitespace input. |
| #1009 | Protected Device operation absolute-expiry guard | Rebased on current main at head 687815619ead5561476b06324c6d5fea87a2aae0; DCO, Contract Compatibility and PR Gate are rerunning. Enforces the seven-day deadline at protected-write authorization. |
| #1011 | Clock/deadline implementation inventory refresh | Open; documentation-only update records schema v23 session deadlines, UTC wall-clock validation and the unresolved rollback/production time-authority boundary. |

Both PRs are independent and target main. Neither is merge-ready until all required checks pass on the unchanged current head.

### 25.3 Core Lite isolation follow-up

The current main source snapshot shows load_settings() ignoring legacy Bridge host/port/certificate environment settings, returning no Bridge host or TLS paths, and surfacing a disabled-profile diagnostic when legacy settings are present. The runtime entry point calls the single _bind_local_listener() helper and passes that listener to Uvicorn; the helper binds the validated loopback host. Existing source-level coverage asserts one socket factory call and the loopback bind tuple. PR #919 subsequently implemented and merged this exact runtime boundary, including legacy Bridge configuration disablement, the single loopback listener and source-level entrypoint regression coverage. Issue #918 is closed against that merged implementation. This closes the local Core Lite listener discrepancy only; it does not prove Android client migration or server-hosted Mother Core integration.

### 25.4 Unchanged hard gates

- OQ-041-001 production authority/fencing/persistence remains unresolved and unselected.
- OQ-041-004 Core Lite policy-revision enforcement is implemented by #921; production persistence/authority and cross-instance guarantees remain unselected.
- OQ-041-009 generic step-up remains acceptance/evidence only; no generic runtime is authorized.
- OQ-041-010 device public-key rotation remains open; session-token renewal is not key rotation.
- OQ-041-012 Android TLS remains open: the new SPKI derivation utility is not authenticated pin material, and Android source integration/hostname/chain/backup-pin proof remains absent.
- Bridge TLS Audit cross-resource reconciliation remains blocked by filesystem/SQLite atomicity and crash-recovery requirements.
- PR #899 remains Draft and unauthorized to merge.
- 047 and 042 remain paused. SQLite remains Core Lite-only; no PostgreSQL, production authority, epoch, fencing or multi-instance semantics are selected.

**041 remains INCOMPLETE.** This update reconciles evidence; it does not declare Audit, Notifications, TLS, identity or Core Lite isolation complete. Do not start 047 or 042.


## 26. Controlling evidence delta — after PRs #1002 and #1007–#1020

This section supersedes the stale active-PR status in section 25. Earlier entries remain historical.

### 26.1 Merged evidence and implementation

- **#1002 — residual OQ/OD evidence reconciliation:** merged. The residual matrix was reconciled through #1001 without declaring 041 complete.
- **#1007 — strict PEM input for offline SPKI derivation:** merged. Rejects PEM bundles and trailing non-whitespace input. This is a Python offline utility; it does not provide authenticated production pins or Android integration.
- **#1009 — absolute Device session-family expiry at protected writes:** merged after a test-fixture correction. Core Lite tests and required-ci passed. Protected-write authorization now checks the seven-day absolute deadline in addition to the shorter session expiry.
- **#1011 — clock/deadline implementation inventory:** merged. Records UTC wall-clock behavior and explicitly leaves rollback-resistant production time authority open.
- **#1013 — Audit legal-hold lifecycle evidence:** merged. Reconciles Owner-only release and bounded retention purge after #958/#970; Core Lite evidence only.
- **#1014 — route-grounded step-up proof-gap register:** merged. Maps current Owner/Device routes and records unknown proof/freshness/TTL/replay fields. It does not approve action tiers or generic step-up.
- **#1015 — Device key-rotation Core Lite source evidence:** merged. Confirms current-key token renewal is not public-key rotation and no rotation lifecycle exists in current schema/runtime.
- **#1016 — authenticated SPKI pin material readiness:** merged. Current and backup SPKI values and canonical production hostname are absent; no values were fabricated.
- **#1017 — Android OkHttp dependency/source inventory:** merged. Current pairing/session code uses HttpsURLConnection and a leaf-certificate DER fingerprint; the inspected app declaration, version catalog and lockfile have no OkHttp/Okio entry. No dependency or Android source/build changed.
- **#1018 — clock/deadline contract candidate evidence:** merged as a candidate appendix only. No clock authority, skew bound, rollback policy, database or fencing choice was made.
- **#1019 — Bridge TLS saga source reconciliation:** merged as evidence. Current filesystem store mutations and SQLite Audit are separate; the saga operation-ID/intent/completion/compensation runtime is not implemented.
- **#1020 — Audit/Notifications failure matrix reconciliation:** merged. Maps failure cases to existing Core Lite tests, identifies remaining source-transition coupling gaps and preserves the production non-claims.

### 26.2 Superseded attempts and current PR inventory

- **#988** was closed without merge and superseded by **#994**, which merged as the Bridge TLS filesystem/Audit candidate protocol.
- **#989** merged as a per-action Owner acceptance worksheet only; it did not select tier/factor/freshness/TTL/replay values.
- #1000/#995 and other stale-base attempts remain historical; #1005 is the merged Owner authentication failure Audit implementation.
- No active 041 implementation/evidence PR remains from this wave. PR #899 remains open Draft and is not authorized to merge.

### 26.3 Remaining hard gates

1. **Production authority/persistence/fencing:** unresolved and unselected. SQLite is Core Lite dev/test only; PostgreSQL is not selected.
2. **Android TLS:** actual authenticated current and backup SPKI pins, canonical production hostname, provenance and permitted source-validation path are still missing. Current Android source remains leaf-certificate fingerprint pinning, not the accepted OkHttp CertificatePinner/SPKI design.
3. **Device public-key rotation:** no rotation runtime/schema exists. Lost/compromised-old-key exception, transition operation allowlist, critical permission catalogue and atomic commit boundary remain unresolved.
4. **Generic step-up:** route evidence is mapped, but action-to-tier, proof factors, freshness, TTL, replay/consumption and critical-permission classification require explicit Owner acceptance. No generic runtime is authorized.
5. **Bridge TLS Audit saga:** Core Lite runtime candidate and failure-injection suite are in PR #1053 (not merged; CI/review pending). The implementation is local SQLite + filesystem only; production transaction, authority and crash guarantees remain open.
6. **Audit/Notifications:** Core Lite writer, outbox, legal-hold release/purge and current failure tests are merged. Production durability, backup/restore and any unproven source-transition coupling are not claimed.

**041 remains INCOMPLETE.** Do not start 047 or 042. Do not touch PR #899, production authority, PostgreSQL, authority epochs, fencing, protected paths or Android/Windows build lanes.


## 28. Desktop handoff status correction — after PRs #998, #1005 and #1026

- **#998** merged as a source inventory only. It did not approve or implement a new Desktop handoff failure Audit event catalogue.
- **#995** and **#1000** closed unmerged; **#1005** is the merged Owner authentication failure Audit implementation. Do not report #1000 as the active successor.
- The successful Desktop handoff path already appends `owner.desktop_login.committed` in the same Core Lite transaction as session expiry update, pending-receipt consumption and committed-receipt creation.
- Validated failure cleanup paths (pending receipt expiry, generation supersession, staged-session missing/expired/revoked, explicit cancellation) can mutate security/session metadata but do not currently append dedicated Audit events in the inspected method. The candidate event names in #998 remain proposals only.
- Do not create Audit rows for arbitrary malformed unauthenticated requests without an accepted bounded policy; no notification recipients are inferred for Desktop handoff events.

No new event catalogue or runtime change is accepted. Core Lite only. PR #899 remains Draft; 047/042 remain paused.


## 29. Historical controlling residual OQ/OD snapshot — before PR #1058 merge (superseded by §30)

This section is the current controlling reconciliation for the evidence wave tracked by Issue #912. Earlier sections remain historical; this section distinguishes merged behavior, documentation decisions and unmerged implementation candidates.

### 29.1 Merged runtime and failure evidence

- **#903 — concurrent Owner recovery starts:** merged implementation. The first accepted recovery ID remains the active pending attempt; the same ID is idempotent; a different ID conflicts and cannot replace/reset the first attempt. This corrects the earlier “different ID replaces pending flow” discrepancy in section 5.2.
- **#907 — Owner recovery failure injection:** merged test coverage for failures at Owner recovery transition boundaries. This strengthens Core Lite evidence only; it does not establish production transaction or multi-instance guarantees.

### 29.2 Merged decision/evidence packets — not runtime implementation

- **#904 — audit policy decision packet:** merged documentation maps the 11 v0.1 audit event types, allowlist/redaction and fail-closed semantics. It explicitly leaves numeric retention periods, read roles, export policy, legal hold and deletion decisions to the Owner. No audit store, database or persistence mechanism was selected by #904.
- **#905 — active-device recovery notification contract:** merged documentation defines durable notification obligation separately from asynchronous delivery, with no rollback of a committed identity transition on delivery failure. Recipient snapshot, channels, retry/backoff, expiry, acknowledgement and unavailable/revoked-device semantics remain Owner decisions. No delivery provider or notification runtime was selected by #905.
- **#906 — policy-version invalidation contract:** merged documentation defines stale-authorization rejection, commit-time revalidation and POLICY_VERSION_MISMATCH semantics. Revision representation, persistence, propagation and transaction mechanism remain unselected. This is not proof of full runtime enforcement across production instances.
- **#910 — OQ-041-015 Core Lite isolation assessment:** merged evidence confirms Core Lite is dev/test-only and identifies the non-loopback TLS Bridge configuration discrepancy against the accepted local-control-plane boundary. It did not change runtime/config/build behavior or close the OQ.
- **#911 — OQ-041-012 Android TLS assessment:** merged evidence confirms current HttpsURLConnection/custom X509TrustManager use and saved leaf-certificate fingerprint pinning, while the GLF-BLK-020 draft identifies OkHttp CertificatePinner. Handshake-level hostname proof, chain validation, authenticated current/backup SPKI pins, rotation, expiry and recovery remain open. No Android dependency/source/build change was made.

### 29.3 Bridge TLS saga — current candidate, not merged

- **PR #1058** adds a Core Lite-only BridgeTlsSaga candidate over the existing filesystem BridgeCertificateStore and SQLite AuditJournal. It includes intent/completion events, 32-hex idempotency keys, compare-before-write compensation, retirement quarantine and startup reconciliation, with failure-injection tests.
- At this historical snapshot, PR #1058 was open and CI was pending. This statement is superseded by §30, which records the later merge.
- Even if merged, this remains Core Lite filesystem/SQLite evidence. It does not prove cross-resource atomicity, production crash consistency, distributed locking, fencing or production authority. Missing authenticated Android SPKI inputs remain a separate gate.

### 29.4 Remaining Owner decisions and hard gates

| Area | Current state | Required before closure |
|---|---|---|
| Audit retention/access/export/legal hold/deletion | Decision packet #904 merged; values not selected | Owner must select numeric retention by class, read roles, export policy, legal-hold and deletion rules |
| Recovery notifications | Contract #905 merged; no provider/runtime selected | Owner must select recipient snapshot semantics, channels, retry/backoff, expiry and acknowledgement/unavailable-device rules |
| Policy revision | Contract #906 merged | Select representation, persistence, propagation and commit-time enforcement boundary; production authority remains separate |
| Core Lite isolation | Evidence #910 merged | Resolve non-loopback TLS Bridge discrepancy and prove the accepted local-only runtime boundary |
| Android TLS | Evidence #911 merged | Authenticated current+backup SPKI pins, canonical hostname, chain/hostname validation, provenance and permitted source-validation path |
| Device key rotation | Evidence remains only | Owner decision for lost/compromised old key, operation allowlist, critical grants and commit boundary |
| Generic step-up | Acceptance worksheet #989 merged | Owner acceptance for every protected action: tier, proof factor, freshness, TTL, binding, replay and failure semantics |
| Bridge TLS saga | PR #1058 open | Required checks/merge, then separate production boundary decisions; Core Lite merge does not close production OQ |

### 29.5 041 disposition

- **041 remains INCOMPLETE.** DeepSeek control review remains NOT_PERFORMED.
- The #903/#907 recovery implementation/test gaps are closed in Core Lite. #904/#905/#906 are decision contracts only. #910/#911 are evidence assessments only. PR #1058 is an unmerged Core Lite candidate.
- Production authority, persistence, database, fencing, epoch and multi-instance semantics remain unselected. Do not choose PostgreSQL.
- PR #899 remains Draft and untouched. 047 and 042 remain paused.
- No Android/Windows build or production Bridge traffic approval is inferred from this reconciliation.


## 30. Controlling residual OQ/OD delta — after PR #1058 merge (2026-12-17)

### 30.1 Newly merged Bridge TLS runtime evidence

- **PR #1058 is merged** at commit `7e568db7c2001128f5cc03c2294b59dec41bd6dd`. The merged implementation adds a Core Lite-only `BridgeTlsSaga` over the existing filesystem `BridgeCertificateStore` and SQLite `AuditJournal`.
- The merged saga records audit intent before filesystem mutation and completion only after post-state readback; uses 32-hex operation idempotency keys and request fingerprints; uses compare-before-write manifest compensation; quarantines retired generations before purge; and reconciles recoverable operation snapshots at startup.
- Failure-injection tests cover audit-intent failure, activation/disable/retirement failures, compensation, idempotent retries and startup reconciliation. A staged-certificate fingerprint mismatch is now mapped to HTTP 409 Conflict, matching the API contract.
- **Scope limit:** this is Core Lite filesystem/SQLite behavior only. It does not prove cross-resource atomicity, distributed crash consistency, multi-instance locking, production TLS pinning, production authority or server-side persistence. It does not select PostgreSQL, fencing or authority epochs.

### 30.2 Adjacent Desktop/plugin progress — not a closure claim

- **PR #1038 merged:** the verified Desktop `package-lock.json` and `Cargo.lock` baseline is now present in main.
- **PR #1046 merged:** Desktop Rust compiler baseline is Rust 1.100.1. This is toolchain evidence only.
- **PR #1069 open:** official Tauri Store 2.5.1 and Window State 2.5.1 are integrated through typed Rust commands; only active navigation preference is persisted, no Store ACL is granted to the WebView, and Window State excludes VISIBLE. Tauri Updater is pinned to 2.14.1. Fast CI and Soft CI passed on the recorded PR head, but exact-head regenerated lockfiles have not yet been promoted/committed in this snapshot. Do not mark this task merged or complete.
- **PR #1067 open:** separate Rust/Wasm plugin-host candidate; it is not a Mother Core integration and is not a 041 authority decision.

### 30.3 Current 041 gates — unchanged unless explicitly closed

| Area | Current state | Required before closure |
|---|---|---|
| Audit retention/access/export/legal hold/deletion | Decision packet #904 merged; numeric values and access rules not selected | Owner selects retention by class, read roles, export policy, legal-hold and deletion rules |
| Recovery notifications | Contract #905 merged; no provider/runtime selected | Owner selects recipient snapshot semantics, channels, retry/backoff, expiry and acknowledgement/unavailable-device rules |
| Policy revision | Contract #906 merged | Select representation, persistence, propagation and commit-time enforcement boundary |
| Core Lite isolation | #919/#922 merged | OQ-041-015 CLOSED only for the Core Lite executable loopback-only network boundary; no production deployment/Android rollout claim |
| Android TLS | #911 evidence remains | Authenticated current+backup SPKI pins, canonical hostname, chain/hostname validation, provenance and permitted source-validation path |
| Device key rotation | Evidence only | Owner decision for lost/compromised old key, transition allowlist, critical grants and commit boundary |
| Generic step-up | #989 is an acceptance worksheet only | Owner accepts every protected action's tier, proof, freshness, TTL, binding, replay and failure semantics |
| Bridge TLS saga | #1058 merged | Core Lite candidate is implemented; production authority, TLS trust and distributed guarantees remain separate open decisions |

### 30.4 Explicit current disposition

- **041 remains INCOMPLETE.** DeepSeek control review remains **NOT_PERFORMED**.
- PR #1058 closes the Core Lite Bridge TLS saga implementation candidate only; it does not close production authority or persistence.
- Production authority, persistence, database, fencing, epochs and multi-instance semantics remain unselected. Do not choose PostgreSQL.
- PR #899 remains Draft and untouched. 047 and 042 remain paused.
- No production Bridge traffic approval or authenticated Android SPKI material is inferred from this merge.


## 31. Core Lite isolation status correction — after PR #919/#922 (2026-12-17)

- **OQ-041-015 is CLOSED for the Core Lite executable loopback-only network boundary** by PR #919, merged commit `f2fd6546bd846c2e00bba0e80f7f3780662074b8`, and companion PR #922.
- `config.py` accepts only the local profile and enforces `GLAFIRA_CORE_HOST=127.0.0.1`. Legacy `GLAFIRA_BRIDGE_HOST`, `GLAFIRA_BRIDGE_PORT`, `GLAFIRA_BRIDGE_TLS_CERT_FILE` and `GLAFIRA_BRIDGE_TLS_KEY_FILE` settings are ignored; the Core Lite profile exposes no Bridge listener and records that it is disabled.
- `__main__.py` binds one validated loopback control listener. It does not create a second non-loopback Bridge socket or TLS server.
- `test_bridge_transport.py` verifies that legacy non-loopback/TLS settings are disabled, a port-only setting cannot enable a listener, and the entrypoint binds only `127.0.0.1`. The Bridge ASGI route tests use an in-process test client and do not prove a network listener exists.
- This closure is limited to the **Core Lite executable network boundary**. It does not prove production Mother Core deployment isolation, Android end-to-end rollout, production TLS trust, server authority, persistence, fencing or multi-instance semantics.
- The previous §30 wording that the discrepancy remained open is superseded by this §31 correction. Delta 009 is a historical snapshot and is superseded by this delta.


## 32. Controlling Owner decision reconciliation — delta 011 (2026-12-17)

See `docs/evidence/glf-041-owner-decision-reconciliation-011.md` for the current accepted policy/implementation matrix. The following policy decisions are now accepted and must not be described as awaiting Owner selection: Audit retention/legal-hold/readers/export; Notification recipient snapshot/polling/retry/expiry/acknowledgement; planned Device key rotation (old-key and new-key proof, 24-hour transition, session revocation at commit, critical-grant reapproval); risk model C for step-up; OkHttp CertificatePinner with current/backup SPKI pins; and the seven-day session-family absolute ceiling.

These acceptances do **not** close implementation. Audit and Notifications still require durable runtime boundaries and failure evidence; Device rotation still requires lost/compromised-old-key exception handling, critical-permission mapping and commit-boundary resolution; step-up still requires per-action acceptance; Android TLS still requires authenticated pin material, canonical hostname and an approved no-build source-validation path. PR #921 and #925 close Core Lite policy-revision/session-expiry slices only. PR #919/#922 close OQ-041-015 only for Core Lite loopback isolation. PR #1058 remains Core Lite filesystem/SQLite evidence only.

Production authority, persistence, database, epoch, fencing and multi-instance semantics remain unselected. Do not choose PostgreSQL. 041 remains INCOMPLETE; DeepSeek control review remains NOT_PERFORMED; 047 and 042 remain paused.


## 32. Controlling Owner-decision and implementation delta — after Issue #1090

This section supersedes older statements about the Owner decisions and Core Lite evidence listed here. Historical sections remain unchanged.

### 32.1 Accepted Owner policy

- Audit retention defaults: SECURITY 365 days, OPERATION 365 days, DELIVERY 90 days, AUTHORITY 7 years. Owner controls legal holds; Owner and granted Security Auditors may read; redacted export is Owner-only.
- Recovery notifications: immutable event-time recipient snapshot, authenticated Mother Core polling, bounded exponential full-jitter retry, seven-day expiry, and separate delivery/acknowledgement states.
- Device key rotation: stable Device ID; old-key and new-key proof; 24-hour transition; Device-session revocation at commit; critical grants require Owner reapproval. Lost/compromised old-key rotation remains fail-closed.
- Risk model C is selected for step-up. Per-action tier/factor/freshness/TTL/binding/replay/failure mapping remains unaccepted.
- Android TLS direction is OkHttp CertificatePinner with SPKI SHA-256 current and backup pins. Authenticated pin values, canonical hostname and permitted no-build validation path remain absent.
- Seven-day absolute session-family ceiling is accepted; #925 implements the Core Lite slice.

### 32.2 Core Lite implementation evidence

- Audit source-transition coverage: #959/#964/#965/#966; reader/export access: #967; retention/legal holds: #970; access-journal fail-closed evidence: #978; export event-ID redaction: #983.
- Notification outbox: #932; recovery event-time recipient snapshot: #964; authenticated Device polling/ACK: #979. Core Lite uses bounded exponential full-jitter retries and seven-day expiry.
- Recovery distinct-ID conflict: #903; recovery failure injection: #907.
- Seven-day absolute session-family expiry: #925.
- Policy-revision enforcement at Core Lite protected-write boundary: #921.
- Loopback-only Core Lite executable boundary: #919/#922; OQ-041-015 is closed only for that boundary.
- Bridge TLS filesystem/SQLite saga: #1058, Core Lite only.

### 32.3 Remaining gates

- Device key-rotation runtime and tests are not implemented. Critical-grant classification must be explicit before the reapproval rule is wired to grants.
- Generic step-up runtime is blocked on the per-action Owner acceptance matrix.
- Android TLS is blocked on authenticated current/backup SPKI pins, canonical hostname and the approved no-build validation path.
- Production authority, persistence, database, transaction model, epoch, fencing, multi-instance semantics and production durability remain unselected.
- DeepSeek control review remains NOT_PERFORMED; the Owner-accepted alternate review is not DeepSeek approval.

**041 remains INCOMPLETE. 047 and 042 remain paused.** No PostgreSQL or production authority/fencing choice is made.


## 33. Controlling status reconciliation — delta 012 (2026-12-17)

See `docs/evidence/glf-041-residual-reconciliation-012.md`. PR #1097 merged the per-action Step-up register draft; its proposed tiers/factors/TTLs remain OWNER_DECISION_REQUIRED. PR #1102 merged the Device lost/compromised-old-key exception options; A/B/C/D remain unselected. The accepted planned rotation policy is unchanged. Neither merge authorizes runtime implementation.

Desktop Store/Window State integration is in PR #1100 and remains subject to required CI and per-SHA Owner approval for workflow changes. The Tauri Community source cache PR #1112 is separate from 041 and is source acquisition only.

Production Audit/Notifications durability and delivery, Android TLS pin/hostname validation, production authority/persistence, fencing and multi-instance semantics remain open. Core Lite Audit/Notification slices are implemented only within the boundaries recorded in delta 010. Do not select PostgreSQL. DeepSeek review remains NOT_PERFORMED; 041 remains INCOMPLETE; 047 and 042 remain paused.

## 34. Controlling Owner decision — Device lost-key exception (delta 013, 2026-12-18)

- Owner explicitly selected **Option A — strict fail-closed** for OQ-041-010 (Issue #1101, closed; decision recorded in PR #1118).
- If the old Device key is lost, inaccessible or suspected compromised, abort planned rotation and revoke the existing Device under the unchanged `device.revoke` contract. Re-enroll as a new Device identity with a new Device ID. No grants transfer automatically; do not preserve the former Device ID or add an offline recovery credential.
- The accepted planned rotation remains unchanged when both old-key and new-key proofs are available: stable Device ID, 24-hour transition, old key active until commit, Device sessions revoked at commit, eligible grants preserved and critical grants reapproved by Owner.
- This closes the **Owner policy-choice** portion of OQ-041-010 only. Critical-grant classification, commit-boundary implementation, runtime tests and production authority/persistence guarantees remain open. Existing `device.revoke` proof semantics are unchanged.
- No API, schema, recovery factor, secret, persistence mechanism, authority topology, database, epoch, fencing or multi-instance decision is authorized. Do not choose PostgreSQL.

**Current effect:** OQ-041-010 Owner choice = RESOLVED_BY_OWNER (A); Device rotation implementation = OPEN; GLAFIRA 041 = INCOMPLETE; DeepSeek review = NOT_PERFORMED; 047 and 042 remain paused.

## 35. Controlling residual reconciliation — delta 014 (2026-12-18)

See `docs/evidence/glf-041-residual-reconciliation-014.md`.

- Lost-old-key Option A is Owner-accepted: abort rotation without old-key proof, revoke the old Device under the unchanged `device.revoke` proof, and re-enroll a new Device ID with no automatic session/grant transfer.
- PR #1128 verifies the current Device scope allowlist and PR #1155 records the Owner-accepted classification: baseline `device:session:self`; Owner-managed `device:operations:write`; Owner-managed `device:projects:read`. The classification is **Owner-accepted by PR #1155**: operations-write is CRITICAL and requires exact Device/scope Owner reapproval after planned same-identity rotation; projects-read is NON-CRITICAL read-only and may be preserved only while live, unexpired and valid under current policy revision. Unknown/future scopes fail closed.
- PR #1127 confirms OkHttp CertificatePinner and current/backup SPKI direction, but canonical hostname, authenticated pins, overlap, configuration provenance and source-only validator permission are still absent. Existing Android code remains HttpsURLConnection/custom leaf-DER pinning; no runtime migration or Android build is authorized.
- Step-up risk model C remains accepted; per-action factor/freshness/binding/replay matrix remains unaccepted.
- Audit/Notifications Core Lite slices remain distinct from production durability/delivery. Production authority, persistence, database, transaction, epoch, fencing and multi-instance semantics remain unselected. Do not choose PostgreSQL.

**Current disposition:** GLAFIRA 041 INCOMPLETE; DeepSeek NOT_PERFORMED; 047 and 042 paused.


## 36. Controlling residual status — delta 015 (2026-12-18)

This section supersedes prior pending-status statements only where explicitly updated below. Historical evidence remains intact.

### 36.1 Device grant classification — OWNER CONFIRMED

- `device:session:self` remains the baseline self-session scope.
- `device:operations:write` is **CRITICAL**. During planned same-identity rotation it requires explicit Owner reapproval bound to the exact Device and scope.
- `device:projects:read` is **NON-CRITICAL** and may be preserved only if the grant remains live, unexpired and valid under the current policy revision.
- Unknown and future grants are **FAIL CLOSED**: never transfer, infer, or auto-approve them.
- Lost-old-key Option A remains stricter: revoke the old Device and enroll a new Device ID; no sessions or grants transfer. The non-critical preservation rule applies only to planned same-identity rotation with both old-key and new-key proofs.

PR #1174 reconciles the accepted classification in the repository evidence. The Owner has explicitly reconfirmed the same mapping on 2026-12-18.

### 36.2 Step-up route coverage — INVENTORY UPDATED, MODEL ROUTE DECIDED

Merged PR #1175 reconciles route coverage across all seven current Mother Core API modules. The Owner subsequently decided that `owner.model.generate` (`POST /owner/v1/model/generate`) remains under existing Owner-session authentication only and is **OUT OF STEP-UP SCOPE**. No R0–R3 tier or action-bound fresh proof is assigned to this route. Existing session validity, expiry and revocation checks, bounded request handling and Model Router controls remain in force.

Risk model C remains accepted. Per-action tiers, factors, freshness, TTL, target binding, replay/consumption and failure semantics for the remaining actions remain unaccepted. No generic Step-up runtime is authorized.

### 36.3 Dependency security — PLAN RECORDED, VULNERABILITIES NOT REMEDIATED

Merged PR #1152 records the Core Lite OSV findings and a remediation sequence. It does not change dependency pins, lockfiles or SBOMs and does not resolve the OSV failure. Exact artifact hashes, coordinated lockfile updates, tests, SBOM regeneration and exact-head OSV rescan remain required. Android dependency findings remain a separate task; Desktop Rust SBOM freshness remains open.

### 36.4 Remaining Owner and production gates

- Android Bridge TLS: canonical production hostname, authenticated current/backup SPKI pins, overlap conditions, configuration provenance and permitted source-only validation remain OWNER_INPUT_REQUIRED. No runtime migration or Android build is authorized.
- Production authority/persistence: writer topology, transaction/commit model, epoch/fencing, migration/rollback, backup/restore and multi-instance guarantees remain unselected. Do not choose a database or production writer topology.
- Audit/Notifications: Core Lite evidence does not establish production durability, delivery or access enforcement.
- DeepSeek control review remains NOT_PERFORMED.

**Current disposition:** GLAFIRA 041 remains INCOMPLETE. PR #899 remains frozen. 047 and 042 remain paused. No production authority, database, fencing or runtime Step-up decision is inferred.


### 36.5 Step-up disposition — `owner.model.generate` OWNER-DECIDED

The Owner explicitly chose to keep `POST /owner/v1/model/generate` under the existing Owner-session authentication only. Mandatory Step-up is **not required** for this route. No R0–R3 tier, fresh proof factor or action-bound Step-up token is assigned. Existing session validity/expiry/revocation checks, bounded request handling and Model Router controls remain in force. This route-specific decision does not accept the remaining Step-up action matrix or authorize a generic Step-up runtime.

## 37. Controlling evidence delta — after PRs #1184, #1188, #1195 and #1198 (2026-12-18)

This section supersedes earlier status statements only where explicitly stated below. Historical evidence remains intact.

### 37.1 Owner decisions reconciled

- **PR #1184 merged:** the Owner decision for `POST /owner/v1/model/generate` is existing Owner-session authentication only; mandatory Step-up is OUT OF STEP-UP SCOPE for this route. Do not assign it an R0–R3 tier, fresh proof factor or action-bound Step-up token. Existing session validity/expiry/revocation, bounded request handling and Model Router controls remain.
- **PR #1188 merged:** stale pending-decision wording was removed from the residual assessment and reconciliation. This is an evidence correction, not acceptance of the remaining per-action Step-up register.
- The remaining protected actions still require explicit per-action Owner acceptance of tier, proof factor, freshness, TTL, target binding, replay/consumption and failure behavior. Generic Step-up runtime remains NOT_AUTHORIZED.
- The Owner-confirmed Device grant mapping and lost-old-key Option A remain as recorded in §36 and delta 014. Planned same-identity Device public-key rotation is still not implemented.

### 37.2 Core Lite dependency-security remediation

- **PR #1195 merged:** Core Lite `cryptography` is pinned to 51.0.1 and `setuptools` to 84.2.1. The corresponding `pyproject.toml`, `requirements.lock` and `packaging-requirements.lock` were updated with exact hashes.
- Exact upstream license texts were added for cryptography Apache-2.0/BSD-3-Clause and setuptools MIT. PyPI provenance is available for all 62 cryptography 51.0.1 release files; PyPI reports no provenance for setuptools 84.2.1. Do not describe checksum pinning as build provenance.
- PR #1195's exact-head PR Gate, Full CI and Contract Compatibility passed. Its post-merge OSV scan initially still saw the old cryptography version in the stale Core Lite SBOM; that scan is superseded for the Core Lite component by the refreshed SBOM in #1198.
- **PR #1198 merged:** the four CycloneDX 1.7 inventories (Core Lite Python, Desktop Node, Desktop Rust and Android Gradle) were regenerated from committed lockfile inputs and validated. The SBOM generator did not install dependencies or run application builds.
- The exact-head OSV scan associated with #1198 still fails: its emitted report contains 149 Maven advisory matches across 15 Android Gradle package coordinates. The emitted findings do not list the remediated Core Lite `cryptography` or `setuptools` versions. This is not a repository-wide OSV-clean result. Android dependency remediation is outside this task and no Android build or source change is authorized here.

### 37.3 Current residual OQ/OD disposition

| Area | Current status |
|---|---|
| OQ-041-001 production authority / persistence / fencing | OPEN / OWNER ARCHITECTURE DECISION REQUIRED. No database, writer topology, epoch, fencing, multi-instance or production transaction model is selected. |
| OQ-041-004 Core Lite policy revision | CLOSED FOR CORE LITE by #921 only; no production/multi-instance guarantee. |
| OQ-041-005 Audit | Core Lite writer, source integrations, access/export, legal-hold/purge and recorded failure evidence remain bounded to the existing local harness. Production durability, authority coupling and cross-instance guarantees remain open. |
| OQ-041-006 Notifications | Core Lite outbox, polling/ACK, recipient snapshots and recorded source integrations remain bounded to the existing local harness. Production delivery/durability guarantees remain open. |
| OQ-041-008 session absolute expiry | CLOSED FOR CORE LITE by #925 and protected-write follow-up #1009 only. |
| OQ-041-009 generic Step-up | Risk model C accepted; `owner.model.generate` excluded by Owner decision; remaining per-action matrix NOT ACCEPTED; generic runtime NOT_AUTHORIZED. |
| OQ-041-010 Device public-key rotation | Owner policy resolved, including lost-old-key Option A and grant classification; runtime transition allowlist, tests and commit-boundary implementation remain OPEN. |
| OQ-041-011 Android Ed25519 anomaly | Existing scoped Owner decision; protected and untouched. |
| OQ-041-012 Android TLS | OkHttp CertificatePinner/SPKI direction accepted; canonical hostname, authenticated current/backup pins, overlap/provenance and permitted source-only validation remain OWNER_INPUT_REQUIRED. No Android source migration/build. |
| OQ-041-013 backup/restore | Deferred; #899 remains Draft and frozen. |
| OQ-041-014 local identity migration | Deferred; 042 remains paused. |
| OQ-041-015 Core Lite isolation | CLOSED FOR THE CORE LITE EXECUTABLE LOOPBACK-ONLY BOUNDARY by #919/#922 only; no production deployment or Android rollout claim. |
| OSS/SBOM security | #1195 Core Lite dependency pins/licenses remediated; #1198 SBOMs refreshed. Repository-wide OSV still reports Android Gradle Maven findings; no global clean claim. |

### 37.4 Remaining work and boundaries

1. Continue only the permitted Core Lite/evidence work for Device rotation, Audit/Notifications reconciliation and the remaining accepted-policy proof gaps. Do not invent missing commit or authority guarantees.
2. Keep Android TLS blocked until the Owner supplies the canonical production hostname, authenticated current and backup SPKI values, overlap conditions and provenance, plus a permitted no-build validation route.
3. Keep generic Step-up blocked until the Owner accepts the remaining per-action matrix. The `owner.model.generate` exclusion is settled and must not be reopened by stale documents.
4. Preserve the Android Gradle OSV findings as a separate recorded risk. Do not change Android source/dependencies or run Android/Windows builds under this task.
5. Do not begin 047 or 042. Keep PR #899 Draft and do not merge it without explicit Owner approval.
6. Do not choose PostgreSQL, production persistence, authority epoch, fencing, multi-instance or production transaction semantics.

**GLAFIRA 041 remains INCOMPLETE.** DeepSeek control review remains NOT_PERFORMED. SQLite remains a Core Lite candidate only. All owner-specified protected paths and build boundaries remain untouched.


## 37. Owner decision reconciliation — 2026-12-18 (supersedes stale residual dispositions)

The Owner supplied the following binding decisions on 2026-12-18. This section supersedes earlier statements in this file that these policy choices were still awaiting Owner selection. It does not claim runtime completion where only a policy or contract has been accepted.

### 37.1 Audit and Notifications — Core Lite acceptance boundary

- **OQ-041-005 Audit: CLOSED FOR CORE LITE.** The Owner accepts the existing Core Lite AuditJournal implementation and its durability/failure evidence as sufficient for 041. Existing source: `apps/mother-core/src/glafira_core/audit.py`; focused tests: `apps/mother-core/tests/test_audit.py`. The current reconciliation records append-only guards, bounded metadata, caller-transaction coupling, failure propagation, retention, Owner/Security Auditor read policy, Owner-only redacted export and legal-hold lifecycle.
- **OQ-041-006 Notifications: CLOSED FOR CORE LITE.** The Owner accepts the existing Core Lite NotificationOutbox implementation and its durability/failure evidence as sufficient for 041. Existing source: `apps/mother-core/src/glafira_core/notifications.py`; focused tests: `apps/mother-core/tests/test_notifications.py`. The current reconciliation records event-time recipient snapshots, idempotent obligations, bounded polling/retry, separate delivery/ACK, seven-day expiry, revoked-Device exclusion and injected storage-failure rollback.
- Production audit durability, production notification delivery, production persistence, cross-instance guarantees and production transaction/authority coupling are deferred to a separate stage and are not 041 acceptance criteria.

### 37.2 Step-up — Owner-approved R0–R3 action matrix

The Owner accepts the per-action R0–R3 model recorded in merged PR #1201 and `docs/architecture/contracts/glf-041-step-up-action-matrix-v0.2.md`:

- R0 — Owner only.
- R1 — Owner plus Security Auditor.
- R2 — Owner plus Step-up proof.
- R3 — Owner plus Step-up proof plus an independent second factor.
- `POST /owner/v1/model/generate` remains Owner-session-only and OUT OF STEP-UP SCOPE, per PR #1184.

The action matrix is now accepted; it is no longer an Owner-decision blocker. **Runtime implementation remains OPEN.** The current proof store/runtime is still action-specific to `device.revoke`; the generic R2 action-bound proof path has not been implemented. The current Core Lite code also does not provide an independently authenticated Security Auditor co-authorization protocol or an independent R3 second-factor provider. R1/R3 actions must fail closed until those mechanisms exist; never downgrade them to R0/R2. No generic runtime or factor-provider completion is claimed by the matrix document.

### 37.3 Planned Device public-key rotation — Owner policy accepted, runtime OPEN

The Owner accepts the 24-hour planned same-identity rotation contract recorded in merged PR #1202 and `docs/architecture/contracts/glf-041-device-key-rotation-v0.2.md`:

- Existing trusted Devices only; preserve the stable Device ID.
- Require proof from both the currently registered old key and proposed new key.
- Keep the old key active until the new key is fixed in the trusted Device record.
- Commit boundary is after the new key is durably recorded; revoke old-key Device sessions at that commit.
- Preserve only eligible live, unexpired, policy-valid non-critical grants; `device:operations:write` is CRITICAL and requires exact Owner reapproval. Unknown/future scopes fail closed.
- Lost/inaccessible/compromised old key follows the already accepted Option A: abort planned rotation, revoke the old Device under the existing `device.revoke` proof, re-enroll with a new Device ID, and transfer no sessions or grants.

**Runtime schema, API, transition allowlist, commit transaction and regression/failure-injection tests remain OPEN.** Existing Device session-token renewal is not public-key rotation. No PostgreSQL, production authority, epoch, fencing or multi-instance choice is implied.

### 37.4 Android TLS — plan accepted, implementation blocked on Owner inputs

Merged PR #1203 records the preparation plan. The Owner will provide the exact canonical hostname and authenticated current/backup SPKI pins. Until those values and their provenance are supplied, do not edit Android source, trust managers, Gradle manifests or lockfiles; do not generate substitute pins; do not run Android/Windows builds. The selected direction remains OkHttp CertificatePinner with normal certificate-chain and hostname verification.

### 37.5 Controlling residual status

| OQ | Current disposition |
|---|---|
| OQ-041-001 production authority/persistence/fencing | OPEN; do not choose PostgreSQL, authority epoch or fencing |
| OQ-041-005 Audit | CLOSED FOR CORE LITE; production guarantees deferred |
| OQ-041-006 Notifications | CLOSED FOR CORE LITE; production guarantees deferred |
| OQ-041-009 Step-up | Owner matrix ACCEPTED; generic runtime OPEN; R1/R3 require missing independent authentication/factor mechanisms |
| OQ-041-010 Device public-key rotation | Owner policy ACCEPTED; runtime schema/API/transaction/tests OPEN |
| OQ-041-012 Android TLS | Plan merged; implementation blocked pending Owner hostname and SPKI pins |
| OQ-041-013 backup/restore | PR #899 remains Draft and frozen |
| GLAFIRA 041 overall | INCOMPLETE; DeepSeek control review NOT_PERFORMED |

Do not start 047 or 042. Do not touch #668, #402, #64, #77, #66, the Android Ed25519 anomaly, P0/P1/P2, CANDIDATE, GAP_CODE, branch protection, required-ci, RRS, Voice, Android/Windows builds or PR #899.


## 38. Controlling residual reconciliation — delta 016 (2026-12-18)

See [glf-041-residual-reconciliation-016.md](glf-041-residual-reconciliation-016.md). This dated delta reconciles the merged implementation evidence from PR #1214 (planned Device key rotation in Core Lite), PR #1239 (end-to-end R2 Device grant Step-up across Core Lite and authenticated Windows Desktop), and PR #1240 (R3 memory purge fail-closed). It records the remaining Android TLS Owner inputs, unavailable R1/R3 independent authorization mechanisms, production authority/persistence decisions and DeepSeek review gate. **GLAFIRA 041 remains INCOMPLETE.** The delta is evidence-only and does not change historical sections, runtime code, schemas, dependencies, Android TLS, production architecture, 042, 047 or subproject blocks.
