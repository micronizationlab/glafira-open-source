# GLAFIRA 041 — Identity Transition Contract Suite v0.2

**Status:** DRAFT — documentation-only contract; not an ADR.
**Snapshot:** 2026-12-18
**Supersedes:** v0.1 draft on branch `docs/identity-transition-suite-v0.1`; preserves its 47 stable transition IDs and Step 2 mapping.
**Model:** Owner → Device → Session → Permission → Operation.
**Authority:** Server-hosted Mother Core remains the sole authority. Core Lite remains dev/test only.
**Implementation:** NOT_AUTHORIZED by this contract. No code, tests, migrations, API, schema, adapter, persistence, database, PostgreSQL, authority epoch or fencing mechanism is selected.
**DeepSeek control review:** NOT_PERFORMED — intentionally deferred until all source downloads, nested dependency/license checks, component integrations, duplicate checks and Android/Desktop/Tauri/Mother Core compatibility checks are complete.
**Provisional alternate review:** v0.1 status was REQUIRED_FIXES; no post-fix independent re-review has been performed. This is not a DeepSeek verdict and cannot substitute for one.
**PR status:** No PR is opened or authorized by this draft. The dispatch gate remains closed until source integration is complete and an actual DeepSeek verdict is recorded.

## Review control status

- DeepSeek control review: NOT_PERFORMED; dispatch is deferred by Owner instruction until all source acquisition and integration gates are complete.
- Provisional alternate review: REQUIRED_FIXES on the v0.1 dump; post-fix re-review: NOT_PERFORMED.
- Executor self-check, a GitHub merge, or a provisional alternate review is not a DeepSeek control verdict.
- This v0.2 contract incorporates the Owner decisions listed below but does not close unrelated Owner blockers or authorize implementation.
- Recovery delay and absolute Session expiry remain separate candidate policy values: 24-hour Owner recovery delay is NOT_ACCEPTED; 7-day absolute Session expiry is NOT_ACCEPTED. Neither is implied by the accepted 24-hour Device key-rotation transition.

## Owner decisions incorporated (2026-12-18)

| Decision area | Accepted disposition | Evidence / boundary |
|---|---|---|
| Planned same-identity Device key rotation | ACCEPTED policy: preserve Device ID; require old-key and new-key proof; 24-hour transition; old key remains active until commit; revoke old Sessions at commit; preserve eligible grants; require explicit reapproval of critical grants | `docs/evidence/glf-041-device-key-rotation-owner-decision-2026-12-17.md`; policy only, implementation mechanism remains unresolved |
| Lost, inaccessible or suspected compromised old Device key | ACCEPTED Option A: abort planned rotation; use existing Owner-bound `device.revoke` proof; then normal pairing and Owner approval create a new Device ID; no Session or Permission transfer | Issue #1101 and merged PR #1142 |
| Device grant classification | ACCEPTED: `device:operations:write` CRITICAL; `device:projects:read` NON-CRITICAL read-only; `device:session:self` BASELINE; unknown/future scopes fail closed | Owner merge of PR #1128 |
| 24-hour Owner recovery delay | NOT_ACCEPTED; remains a candidate only | OQ-041-002 / OD-041-004 |
| 7-day absolute Session expiry | NOT_ACCEPTED; remains a candidate only | OQ-041-004 / OD-041-004 |
| Production persistence, authority epoch, fencing and multi-instance behavior | NOT_SELECTED | Separate ADR and Owner decision required |

These decisions are policy boundaries only. They do not select the pending-rotation record, proof envelope, transaction/isolation level, clock source, notification delivery, database, persistence provider, adapter or production authority mechanism.

## Supply-chain gate status (2026-12-18)

**Status: INCOMPLETE — DeepSeek dispatch remains blocked.**

- Portfolio metadata acquisition: PR #1156. The first trusted acquisition attempt failed closed because the GitHub Actions secret `GLAFIRA_APPROVED_HTTPS_PROXY` was not configured; the resulting 997-byte artifact is only a failure inventory, not source evidence. PR CI now runs local tests only.
- Tauri v2 source metadata: PR #1158. Source acquisition is restricted to trusted push/manual dispatch and requires the same approved proxy secret.
- AndroidX source JAR/POM metadata: PR #1172. Source acquisition is restricted to trusted push/manual dispatch and requires the same approved proxy secret.
- Windows-native source metadata: PR #1173. Source acquisition is restricted to trusted push/manual dispatch and requires the same approved proxy secret.
- Previous source artifacts remain historical/partial until the current bounded metadata artifacts are generated and every candidate-count/truncation flag is reconciled.
- No completeness claim is made for nested licenses, NOTICE files, transitive dependencies, duplicates or platform compatibility until those artifacts are inspected.

The approved proxy secret must be configured in repository Actions secrets as `GLAFIRA_APPROVED_HTTPS_PROXY` using the owner-approved HTTP CONNECT endpoint. No workflow may fall back to direct network access. The DeepSeek review must not be dispatched until source acquisition, nested dependency/license review, component integration, duplicate detection and Android/Desktop/Tauri/Mother Core compatibility gates are all complete.

## A. Stable transition ID catalog

IDs are stable contract identifiers, not API names or implementation commitments.

| ID | Object | Transition |
|---|---|---|
| IDN-OWNER-01 | Owner | uninitialized → active |
| IDN-OWNER-02 | Owner | active → recovery_pending |
| IDN-OWNER-03 | Owner | recovery_pending → active |
| IDN-OWNER-04 | Owner | active → compromised |
| IDN-OWNER-05 | Owner | compromised → active |
| IDN-OWNER-06 | Owner | active → locked |
| IDN-OWNER-07 | Owner | locked → active |
| IDN-DEVICE-01 | Device | unregistered → enrollment_pending |
| IDN-DEVICE-02 | Device | enrollment_pending → active |
| IDN-DEVICE-03 | Device | enrollment_pending → revoked |
| IDN-DEVICE-04 | Device | enrollment_pending → expired |
| IDN-DEVICE-05 | Device | active → suspended |
| IDN-DEVICE-06 | Device | suspended → active |
| IDN-DEVICE-07 | Device | active → revoked |
| IDN-DEVICE-08 | Device | suspended → revoked |
| IDN-DEVICE-09 | Device | active → expired |
| IDN-DEVICE-10 | Device | suspended → expired |
| IDN-SESSION-01 | Session | challenge_pending → active |
| IDN-SESSION-02 | Session | active → renewal_pending |
| IDN-SESSION-03 | Session | renewal_pending → active |
| IDN-SESSION-04 | Session | active → revoked |
| IDN-SESSION-05 | Session | renewal_pending → revoked |
| IDN-SESSION-06 | Session | active → expired |
| IDN-SESSION-07 | Session | renewal_pending → expired |
| IDN-SESSION-08 | Session | active → invalidated |
| IDN-PERM-01 | Permission | not_granted → pending |
| IDN-PERM-02 | Permission | pending → active |
| IDN-PERM-03 | Permission | pending → revoked |
| IDN-PERM-04 | Permission | active → suspended |
| IDN-PERM-05 | Permission | suspended → active |
| IDN-PERM-06 | Permission | active → revoked |
| IDN-PERM-07 | Permission | suspended → revoked |
| IDN-PERM-08 | Permission | active → expired |
| IDN-PERM-09 | Permission | suspended → expired |
| IDN-OP-01 | Operation | received → validated |
| IDN-OP-02 | Operation | validated → authorized |
| IDN-OP-03 | Operation | authorized → committing |
| IDN-OP-04 | Operation | committing → committed |
| IDN-OP-05 | Operation | committing → failed |
| IDN-OP-06 | Operation | validated → rejected |
| IDN-OP-07 | Operation | authorized → rejected |
| IDN-OP-08 | Operation | committed → tombstoned, if required by policy |
| IDN-RECOVERY-01 | Recovery | recovery start; maps to OWNER-02 |
| IDN-RECOVERY-02 | Recovery | pending → delay_satisfied |
| IDN-RECOVERY-03 | Recovery | delay_satisfied → completed; maps to OWNER-03 |
| IDN-RECOVERY-04 | Recovery | pending → aborted_or_expired |
| IDN-RECOVERY-05 | Recovery | completion → prior_access_revoked |

Total: 47 transitions. Device revoked, Session revoked and Permission revoked are terminal for their respective identities/IDs. A revoked Device can regain trust only through a new enrollment and new identity procedure. Operation failed → rejected/tombstoned semantics remain UNKNOWN pending owner policy.

**Accepted policy composition — lost-old-key Option A:** use the existing `IDN-DEVICE-07` transition to revoke the old active Device, then the existing `IDN-DEVICE-01` and `IDN-DEVICE-02` transitions for normal new-Device enrollment and Owner approval. The replacement receives a new Device ID; no alias, Session transfer or Permission transfer is permitted. This adds no recovery transition ID or API.

**Planned key rotation remains a separate accepted policy:** same Device ID, old-key and new-key proof, 24-hour transition, old key active until commit, Session revocation at commit, eligible grant preservation and critical-grant reapproval. The exact pending/commit/abort persistence and concurrency mechanism remains UNKNOWN and is not selected here.

## B. Authorization matrix

### B1. Roles and global rules

Roles: Owner principal; independent Owner recovery principal; enrolled Device; current Session principal; Mother Core lifecycle; Mother Core policy evaluator. Client UI, renderer/WebView, outbox, model, agent, external provider and Core Lite are never authority initiators.

For every row below, “allowed” means may request/trigger the transition subject to Mother Core checks; it never means the client can set the target state. “Forbidden” includes all client-side self-approval, cached claims and local authority assertions.

Universal checks: current authority identity; current Owner state; exact Device identity/key where applicable; exact Session and its parent bindings; current policy version; exact Permission/resource/scope; required step-up; required evidence consumption; audit commitment. Target state becomes visible only after durable confirmation.

### B1a. Owner-accepted Device scope classification

| Exact scope | Class | Same-identity planned rotation | Lost-key Option A replacement |
|---|---|---|---|
| `device:session:self` | BASELINE | Re-evaluate against current Device/Session state; not an Owner-managed grant | New Device receives only this baseline scope by default |
| `device:projects:read` | NON-CRITICAL, read-only | May be preserved only while live, unexpired and bound to current policy revision | Never transferred automatically |
| `device:operations:write` | CRITICAL | Requires explicit Owner reapproval after key rotation commit | Never transferred automatically; explicit Owner grant required |
| Unknown or future scope | UNCLASSIFIED; fail closed | Deny until explicitly classified | Deny until explicitly classified |

### B2. Per-transition authorization records

| Transition IDs | Allowed initiator | Forbidden initiator | Required O/D/S/P presence | Required proof / preconditions | Postconditions and object effects | Audit / failures / races |
|---|---|---|---|---|---|---|
| OWNER-01 | Owner setup flow | Any client asserting activation | No Owner; others N/A | Owner password proof; setup eligibility; audit commitment | Create one Owner, credential verifier, recovery verifier and authority metadata; exactly one active Owner | AUDIT-01; INVALID_FORMAT, MISSING_EVIDENCE, AUDIT_UNAVAILABLE, STORAGE_UNAVAILABLE; race duplicate setup |
| OWNER-02 / RECOVERY-01 | Active Owner via recovery flow | Device-only, anonymous client | O active; D/S optional; P N/A | Recovery-key proof; current policy; candidate recovery delay: 24h, pending owner confirmation; mechanism UNKNOWN; notification obligation | Owner recovery_pending; dangerous/trust-changing operations blocked | AUDIT-03; MISSING_EVIDENCE, REPLAY_DETECTED, AUDIT_UNAVAILABLE; race dangerous OP and second recovery |
| OWNER-03 / RECOVERY-03 | Independent recovery principal | Ordinary stale Session alone | O recovery_pending; active D confirmation if available; S ordinary insufficient | Recovery-key proof, delay satisfied, required device confirmation or approved no-device evidence, audit and notification obligation | Owner active with replacement verifier; old access revoked | AUDIT-03; RECOVERY_DEADLINE_NOT_MET, CLOCK_SOURCE_UNSAFE, AUDIT_UNAVAILABLE; race recovery/revoke/login |
| OWNER-04 | Mother Core security lifecycle on confirmed evidence | Client self-labeling compromise | O active; other objects evaluated | Verified compromise evidence + policy version | Owner compromised; ordinary operations blocked | AUDIT-02; OWNER_NOT_ACTIVE, POLICY_VERSION_MISMATCH, AUDIT_UNAVAILABLE; race OP commit |
| OWNER-05 | Owner recovery principal / owner-confirmed security process | Ordinary device/session alone | Owner compromised; old D/S untrusted as sole proof | Independent Owner proof, remediation evidence, step-up if required | Owner active only after affected trust/access reset | AUDIT-02; MISSING_EVIDENCE, AUDIT_UNAVAILABLE; race recovery and revocation |
| OWNER-06 | Owner or Mother Core security lifecycle | Client self-lock assertion | O active | Owner proof or verified trigger; policy version | Owner locked; new Sessions and protected Operations denied | AUDIT-02; OWNER_LOCKED, AUDIT_UNAVAILABLE; race SESSION-01 and OP commit |
| OWNER-07 | Owner with current proof or Core policy release | Device-only unlock | O locked | Owner password proof, step-up if required, release criteria | Owner active; revoked children remain revoked | AUDIT-02; MISSING_EVIDENCE, AUDIT_UNAVAILABLE; race recovery |
| DEVICE-01 | Owner-initiated enrollment; unknown Device may request only | Device approving itself | O active; D unregistered; owner S; enrollment P | Enrollment challenge + Device Ed25519 signature + authority/key binding + policy version | Pending enrollment only; create a new Device identity and challenge state; for Option A the Device ID must differ from the revoked identity | AUDIT-04; UNKNOWN_DEVICE, REPLAY_DETECTED, CHALLENGE_EXPIRED; race duplicate claim |
| DEVICE-02 | Owner explicit confirmation | Device self-approval | O active; D pending; owner S; owner enrollment P | Device signature, one-time challenge consumption, owner proof, step-up, policy version | Device active; only explicit minimal initial grants created; Option A transfers no grants or Sessions from the revoked Device | AUDIT-04; CHALLENGE_ALREADY_CONSUMED, STEP_UP_REQUIRED, AUDIT_UNAVAILABLE; race revoke/expire |
| DEVICE-03 | Owner cancellation/rejection; Core may close invalid pending attempt | Pending Device claiming activation | O active for owner action; D pending | Owner proof and pending enrollment reference | Pending Device revoked/cancelled; no permissions | AUDIT-04; TRANSITION_NOT_ALLOWED; race approval/expiry |
| DEVICE-04 | Mother Core lifecycle | Client extending challenge | D pending | Expiry evidence and current authority | Enrollment expired; challenge unusable | AUDIT-04; CLOCK_SOURCE_UNSAFE, STORAGE_UNAVAILABLE; race approval |
| DEVICE-05/06 | Owner with current Session | Device self-restoration; client permission mutation | O active; D active/suspended; owner S; admin P | Owner proof, step-up as policy requires, policy version; fresh Device proof if required | Suspend/restore Device; restore does not reinstate revoked grants | AUDIT-05; STEP_UP_INVALID, POLICY_VERSION_MISMATCH; race revoke/expiry/OP |
| DEVICE-07/08 | Owner with current Session or Core security lifecycle | Revoked Device | O active unless approved emergency path; D active/suspended; owner S; revoke P | Existing one-time Owner action proof: fresh Owner password; bound to active Owner Session, action `device.revoke` and exact Device ID; 60-second TTL; current policy and audit | Device revoked; all child Sessions and Owner-managed Permissions invalidated/revoked within one boundary; proof consumed once | AUDIT-05; DEVICE_REVOKED, PROOF_REPLAYED, AUDIT_UNAVAILABLE; race renewal/permission/OP |
| DEVICE-09/10 | Mother Core lifecycle | Client extending trust | D active/suspended | Expiry evidence and current policy | Device expired; child Sessions/Permissions invalidated | AUDIT-05; CLOCK_SOURCE_UNSAFE, AUDIT_UNAVAILABLE; race session renewal/OP |
| SESSION-01 | Owner login or enrolled Device request | Client minting Session | O active; D active for device Session; S absent; requested P evaluated | Owner password proof OR Device signature + challenge; consume challenge; policy version | Create Session bound to Owner, Device, authority; short TTL and immutable absolute expiry ceiling, candidate value 7 days from initial auth, pending owner confirmation | AUDIT-06; OWNER_LOCKED, DEVICE_NOT_ACTIVE, REPLAY_DETECTED, AUDIT_UNAVAILABLE; race Owner lock/Device revoke |
| SESSION-02 | Current Session requests renewal | Anonymous client | O/D/S active; P current | Session bearer proof, refresh proof/device signature, challenge and policy version | Renewal pending; no expiry extension yet | AUDIT-06; SESSION_EXPIRED, REPLAY_DETECTED; race revoke/absolute expiry |
| SESSION-03 | Same Owner/Device renewal flow | Client activating replacement locally | O/D active; old S valid; P current | Refresh proof, Device signature, challenge consumed, policy version | New Session issued and old Session revoked atomically; absolute expiry unchanged | AUDIT-06; SESSION_REVOKED, SESSION_EXPIRED, AUDIT_UNAVAILABLE; race revoke/Device revoke |
| SESSION-04/05 | Owner admin; Session holder may request self-revoke; Core security lifecycle | Other client revoking without authority | Parent valid as applicable; S active/pending | Session proof for self-revoke; owner proof + step-up for admin revoke | Session revoked terminally; operations on it denied | AUDIT-06; UNKNOWN_SESSION, AUDIT_UNAVAILABLE; race renewal/OP |
| SESSION-06/07 | Mother Core lifecycle | Client extending expiry | Session recorded | Expiry evidence | Session expired; no renewal beyond absolute ceiling | AUDIT-06; CLOCK_SOURCE_UNSAFE; race renewal/OP |
| SESSION-08 | Mother Core lifecycle after parent/policy change | Client restoring invalidated Session | Parent or policy invalid | Current parent state and policy version | Session invalidated; protected operations denied | AUDIT-06; POLICY_VERSION_MISMATCH; race OP commit |
| PERM-01 | Owner requests grant | Device self-grant | O active; D active if device-scoped; owner S; P absent | Owner proof, policy version, step-up if required | Pending grant request only | AUDIT-07; STEP_UP_REQUIRED, POLICY_VERSION_MISMATCH; race duplicate request |
| PERM-02 | Owner approves | Device approves own grant | O active; D active; owner S; P pending | Owner proof, step-up, exact resource/scope, policy version | Active exact grant; no blanket rights | AUDIT-07; STEP_UP_INVALID, AUDIT_UNAVAILABLE; race revoke/OP |
| PERM-03 | Owner rejects/cancels | Device self-rejecting as owner | O active for owner action; P pending | Owner proof | Pending grant revoked; never active | AUDIT-07; TRANSITION_NOT_ALLOWED; race approval |
| PERM-04/05 | Owner with current Session | Device altering own grant | O active; D as applicable; owner S; P active/suspended | Owner proof, step-up if required, policy version | Suspend/restore exact grant; re-evaluate scope before restore | AUDIT-07; STEP_UP_REQUIRED, POLICY_VERSION_MISMATCH; race revoke/OP |
| PERM-06/07 | Owner with current Session or Core security lifecycle | Client self-revoke/restore manipulation | O active unless security emergency; P active/suspended | Owner proof + step-up + policy version | Grant revoked; incompatible Sessions invalidated as required | AUDIT-07; AUDIT_UNAVAILABLE; race OP/session renewal |
| PERM-08/09 | Mother Core lifecycle | Client extending grant | P active/suspended | Expiry evidence | Grant expired and denied | AUDIT-07; CLOCK_SOURCE_UNSAFE; race OP |
| OP-01 | Authenticated client may submit | Anonymous client claiming acceptance | Parent references are untrusted until checked | Idempotency key, request identity and valid shape | Validated only; no domain effect | AUDIT-08 or safe validation event; INVALID_FORMAT, IDEMPOTENCY_CONFLICT |
| OP-02 | Mother Core policy evaluator | Client asserting authorized | O/D/S/P all current | Session proof, Device binding, policy version, exact scope | Transient authorized state only; not durable permission | AUDIT-08; OWNER_NOT_ACTIVE, DEVICE_REVOKED, POLICY_VERSION_MISMATCH |
| OP-03 | Mother Core commit path | API precheck alone; client | O/D/S/P rechecked current | Same operation identity, current policy, commit-time authorization | Enter committing only after fresh authorization | AUDIT-08; AUTHORIZATION_FAILED_AT_COMMIT; race revoke/expiry/policy |
| OP-04 | Mother Core commit path | Client marking accepted | committing | Idempotency identity, durable effect and audit commitment | Effect + receipt committed atomically | AUDIT-08; STORAGE_UNAVAILABLE, AUDIT_UNAVAILABLE; race duplicate ID |
| OP-05 | Mother Core commit path | Client fabricating failure/receipt | committing | Failure evidence; transaction abort | No partial effect and no false receipt | AUDIT-08 if available; STORAGE_UNAVAILABLE; retry same ID only after reconciliation |
| OP-06/07 | Mother Core | Client changing rejected status | validated/authorized | Failure class, current state and audit where security-relevant | Rejected; no domain effect | AUDIT-08; TRANSITION_NOT_ALLOWED, AUTHORIZATION_FAILED_AT_COMMIT |
| OP-08 | Mother Core lifecycle | Client tombstoning accepted ID | committed | Existing receipt and explicit tombstone policy | ID closed where policy requires; no second effect | AUDIT-08; policy unknown; race retry/reconciliation |
| RECOVERY-02 | Mother Core lifecycle | Client declaring delay elapsed | recovery pending | Deadline evidence and safe clock evidence, mechanism UNKNOWN | candidate minimum recovery delay: 24h, pending owner confirmation; clock safety mechanism UNKNOWN | AUDIT-03; RECOVERY_DEADLINE_NOT_MET, CLOCK_SOURCE_UNSAFE |
| RECOVERY-04 | Owner recovery principal or Core expiry lifecycle | Ordinary client | recovery pending | Owner cancellation proof or expiry evidence | Recovery aborted/expired; no old access restored | AUDIT-03; AUDIT_UNAVAILABLE; race completion/new start |
| RECOVERY-05 | Mother Core as part of completion | Client independently revoking other devices | Recovery completing | Completion proof and audit/notification obligations | Revoke old sessions/devices/access and replace verifier as one recovery outcome | AUDIT-03; STORAGE_UNAVAILABLE, AUDIT_UNAVAILABLE; race login/renewal/enrollment |

All rows require policy-version checking where policy governs the transition. Required challenge consumption is limited to challenge-backed flows and must be exactly once. Required audit is fail-closed for security-critical changes. A pre-commit authorization result is never a durable entitlement.

## C. Evidence matrix

No token, cookie, header, challenge encoding, signature envelope or storage schema is selected. “Verifier only” means secret material is not retained in open form; exact verifier mechanism is UNKNOWN unless already fixed by owner decision.

| Evidence | Applicable transitions | One-time / bindings | TTL / absolute expiry | Replay / restart | Storage, logging and revocation |
|---|---|---|---|---|---|
| Owner password proof | OWNER-01, OWNER-06/07, owner login/admin | Per auth; Owner-bound | Flow TTL UNKNOWN | Replay-resistant; auth state survives restart as required | Verifier only; never log password/proof; credential change effects follow owner policy |
| Owner device.revoke action proof | DEVICE-07/08; lost-key Option A | Single-use; bound to active Owner Session, exact action `device.revoke` and exact Device ID | 60 seconds | Consumed once; replay denied; old Device remains revoked after restart | Existing proof verifier only; never log raw proof/password; no new recovery credential or schema |
| Owner recovery key proof | OWNER-02/03, RECOVERY-01/03 | Single recovery lifecycle; Owner-bound; independent of lost Session | candidate recovery delay: 24h, pending owner confirmation; mechanism UNKNOWN; proof TTL UNKNOWN | Parallel/replay prevention; recovery state durable | Verifier only; never log key; compromise triggers all-device revoke |
| Device Ed25519 signature | DEVICE-01/02, SESSION-01/03, device-bound requests | Challenge/transcript + Owner/Device/authority bound | Challenge TTL UNKNOWN | Replay resistant; consumed challenge durable | Public identity only; private key never stored/logged by Core; revoke blocks future use |
| Enrollment challenge | DEVICE-01…04 | Single-use; intended authority + Device key + enrollment attempt | Expiry required; duration UNKNOWN | Exactly-once consumption and durable consumed state | Secret verifier or safe representation; raw secret never logged; cancel/expire closes it |
| Session bearer proof | SESSION-04 self-revoke, OP-02/03 | Owner/Device/Session-bound | Short TTL; absolute expiry required; candidate absolute session expiry ceiling: 7 days from initial auth, pending owner confirmation | Current validity/revocation survives restart | Verifier only; open token never stored/logged; parent revoke invalidates |
| Session refresh proof | SESSION-02/03 | Old Session + Owner + Device + challenge-bound | Must not outlive absolute expiry | Replay prevented; renewal state durable | Verifier only; old Session revoked atomically on success |
| Step-up proof | Owner/device/grant protected actions | Single-use; Owner + Session + action + resource bound | Short-lived; exact TTL UNKNOWN; cannot extend absolute Session expiry | Replay denied; consumption durable | Verifier/consumption state only; never log proof; parent revoke invalidates |
| Policy version proof | All protected transitions, OP commit | Current version bound to evaluation/resource | Current evaluation only | Rechecked at commit; policy survives restart | Version is non-secret; stale version denied |
| Operation idempotency key | OP-01…08 | Stable logical operation identity; Owner/Device/domain-bound | Existing 90-day horizon where ADR-0012 applies; other retention UNKNOWN | Same fingerprint returns same outcome; conflicting fingerprint denied; durable | Not a credential; never log payload/secrets; tombstone rules owner/policy-gated |
| Audit commitment | Every critical transition | Transition/request/operation correlation | Retention UNKNOWN | Atomic with transition; durable | Metadata only; fail closed if unavailable |
| Notification obligation event | Recovery and owner-defined critical notices | Event + recipient class/ref bound | Delivery deadline UNKNOWN | Obligation durable before delivery; retries do not duplicate meaning | Metadata only; no secrets/content; delivery mechanism UNKNOWN |

## D. Transaction boundary matrix

Semantic atomicity only; no database, lock, isolation or adapter mechanism is selected.

| Boundary ID | Atomic outcome | Required authorization and audit | Failure before / after commit | Cache and notification effects | Forbidden during transition / races |
|---|---|---|---|---|---|
| TX-IDN-01 Owner setup | Owner + credential verifier + recovery verifier + authority metadata | No Owner exists; setup proof; AUDIT-01 | Before: no Owner. After: durable Owner; lost response cannot create second Owner | Clear setup cache; notification only if policy | Concurrent setup/recovery |
| TX-IDN-02 Enrollment claim | Challenge consumed exactly once + pending Device/key binding + audit | Authority/device proof; AUDIT-04 | Before: no claim. After: claim durable and replay denied | Pending cache refreshed; no activation notification yet | Duplicate claim/replay/approval |
| TX-IDN-03 Device approval | Owner proof + Device active + explicit minimal grants + audit | Owner Session + step-up + current policy; AUDIT-04 | Before: pending remains. After: active only after verified response | Clear pending cache; notification obligation if required | Revoke/expiry/grant race |
| TX-IDN-04 Session issue | Challenge consumed + Session + bindings + absolute expiry + audit | Owner/Device proof + policy; AUDIT-06 | Before: no active Session. After: durable Session; lost response reconciled | Client stores credential only after verified result | Owner lock, Device revoke, replay |
| TX-IDN-05 Session renewal | New Session issued + old Session revoked + challenge consumed + audit | Old Session/parents rechecked; AUDIT-06 | Before: no partial replacement. After: one replacement, old ID revoked | Replace client cache after verified result | Revoke, expiry, parent revoke |
| TX-IDN-06 Permission mutation | Step-up consumption + grant change + incompatible Session invalidation + audit | Owner Session + current policy; AUDIT-07 | Before: old state. After: new grant state and invalidations durable | Clear affected grant/session caches | Operation commit, renewal, competing grant |
| TX-IDN-07 Device revoke | Device revoke + all child Session/Permission invalidations + audit | Owner proof + step-up or owner-approved emergency rule; AUDIT-05 | Before: old state. After: terminal revoke | Purge all device trust/grant cache; durable notification obligation | Operation commit, renewal, grant mutation |
| TX-IDN-08 Recovery start | Verify recovery proof + pending state/deadline + restrictions + audit + notification obligation | Independent proof; AUDIT-03 | Before: no pending recovery. After: durable pending restrictions | Invalidate cached owner grants; notify after obligation commit | Dangerous operation, second recovery |
| TX-IDN-09 Recovery completion | Verify delay/evidence + replace verifier + revoke old access means + audit + notification obligation | Current recovery/deadline; AUDIT-03 | Before: remains pending. After: old access revoked; new state durable | Purge old access cache; notification delivery is separate | Login, renewal, enrollment, recovery abort |
| TX-IDN-10 Operation commit | Recheck Owner/Device/Session/Permission/policy + domain effect + receipt + audit | Commit-time authorization in same boundary; AUDIT-08 | Before: no effect/receipt. After: effect and receipt durable; lost ACK reconciled by same ID | Client accepts only after verified durable ACK | Revoke, expiry, policy change, duplicate ID |
| TX-IDN-11 Audit/notification obligation | Required audit and notification obligation committed with protected transition | Audit commitment mandatory; AUDIT-10 obligation | Audit unavailable: protected transition fails closed. Post-commit delivery failure does not undo obligation | Durable obligation retried separately | Audit outage vs transition; delivery failure vs obligation commit |

External notification delivery is not local transaction success. Only the obligation is atomic with the protected transition. A transport failure after commit is an unknown response, not proof of rollback. No dual-write or second authority.

## E. Race matrix

| Race | Allowed outcome | Forbidden outcome | Serialization meaning | Client error class | Audit / restart / unknown |
|---|---|---|---|---|---|
| Two claims, one challenge | At most one consume | Two activations | Single winner | CHALLENGE_ALREADY_CONSUMED / REPLAY_DETECTED | Durable enrollment event; challenge mechanism UNKNOWN |
| Device approve vs revoke | Ordered result; revoke remains terminal if it wins | Revoke overwritten by approval | Approval cannot overwrite later revoke | DEVICE_REVOKED / CONCURRENCY_CONFLICT | Both events durable |
| Session renewal vs revoke | Revoke wins if ordered first; otherwise replacement+old revoke atomic | Revoked Session renewed | One lifecycle order | SESSION_REVOKED / CONCURRENCY_CONFLICT | Durable session events |
| Permission revoke vs OP commit | OP commits before revoke or is denied after revoke | Commit after completed revoke | Recheck at commit | AUTHORIZATION_FAILED_AT_COMMIT | Durable permission/op audit |
| Device revoke vs OP commit | OP commits before revoke or denied after | Commit after completed device revoke | Recheck Device at commit | DEVICE_REVOKED / AUTHORIZATION_FAILED_AT_COMMIT | Durable device/op audit |
| Owner lock vs Session issue | Issued before lock then invalidated, or denied after lock | New Session after lock | Check Owner at issue and commit | OWNER_LOCKED | Durable lock/session events |
| Recovery start vs dangerous OP | OP before recovery or rejected after pending | Dangerous operation bypasses recovery | Recovery restrictions at commit | OWNER_RECOVERY_PENDING | Durable recovery/op events |
| Two recovery starts | One pending flow | Parallel active recoveries | Single active lifecycle | CONCURRENCY_CONFLICT / REPLAY_DETECTED | Durable recovery state |
| Two identical Operation IDs | One effect; same fingerprint returns same result | Two effects or divergent receipts | One logical outcome | IDEMPOTENCY_CONFLICT on mismatch | Durable receipt |
| Challenge replay | First consume only | Reuse consumed/expired challenge | Single-use | CHALLENGE_ALREADY_CONSUMED / REPLAY_DETECTED | Consumption survives restart |
| Step-up replay | One protected action only | One proof authorizes multiple actions | Single-use | STEP_UP_INVALID / REPLAY_DETECTED | Consumption survives restart |
| Absolute expiry vs renewal | Renew only before ceiling; otherwise fresh auth | Renewal moves absolute expiry | Absolute ceiling wins | SESSION_EXPIRED | Durable expiry; clock mechanism UNKNOWN |
| Policy change vs OP commit | Current compatible policy or deny | Commit under stale policy | Recheck current version | POLICY_VERSION_MISMATCH | Policy/op audit |
| Audit unavailable vs security transition | Deny transition | Security change without audit | Fail closed | AUDIT_UNAVAILABLE | Audit recovery mechanism UNKNOWN |
| Notification obligation vs delivery failure | Obligation committed; delivery retried/tracked separately | Claim delivery or roll back committed change | Obligation precedes delivery | NOTIFICATION_OBLIGATION_FAILED | Obligation durable; delivery mechanism UNKNOWN |

## F. Failure taxonomy

Retry means only after reconciling current state; no failure may create a false receipt. Terminality is policy-dependent unless explicitly stated.

| Class | Retry | New step-up / Session / enrollment | Audit | Terminal Operation ID | False receipt | Clear client cache | Owner decision |
|---|---|---|---|---|---|---|---|
| INVALID_FORMAT | After correction | No / No / No | Safe validation metadata | No | No | No | No |
| MISSING_EVIDENCE | After proof supplied | Maybe / maybe / maybe | Security denial | No | No | Maybe | No |
| UNKNOWN_DEVICE | After enrollment | No / No / Yes | Denial | No | No | Yes | No |
| UNKNOWN_SESSION | Reauthenticate | No / Yes / No | Denial | No | No | Yes | No |
| UNKNOWN_PERMISSION | Request grant | Maybe / No / No | Denial | No | No | Yes | No |
| OWNER_NOT_ACTIVE | After owner restored | No / maybe / No | Denial | No | No | Yes | No |
| OWNER_RECOVERY_PENDING | Only permitted recovery action | No / No / No | Recovery restriction | No | No | Yes | No |
| OWNER_COMPROMISED | After recovery | Yes / Yes / as required | Critical event | No | No | Yes | Restoration criteria |
| OWNER_LOCKED | After authorized unlock | No / maybe / No | Lock event | No | No | Yes | Lock policy details |
| DEVICE_NOT_ACTIVE | After approval | No / No / maybe | Denial | No | No | Yes | No |
| DEVICE_SUSPENDED | After owner restoration | No / No / No | Denial | No | No | Yes | Restore policy |
| DEVICE_REVOKED | No same identity | No / Yes / Yes | Critical revoke | No | No | Yes | No |
| DEVICE_EXPIRED | New enrollment | No / No / Yes | Expiry event | No | No | Yes | Expiry policy |
| SESSION_REVOKED | No same ID | No / Yes / No | Revoke event | No | No | Yes | No |
| SESSION_EXPIRED | New auth | No / Yes / No | Expiry event | No | No | Yes | Clock mechanism |
| SESSION_INVALIDATED | Reauthenticate after parent fixed | No / Yes / No | Invalidation | No | No | Yes | No |
| PERMISSION_NOT_GRANTED | Request grant | Maybe / No / No | Denial | No | No | Yes | No |
| PERMISSION_PENDING | Wait owner decision | No / No / No | Pending event | No | No | No | Approval policy |
| PERMISSION_SUSPENDED | After owner restoration | Maybe / No / No | Suspension | No | No | Yes | Restore policy |
| PERMISSION_REVOKED | New grant request | Maybe / maybe / No | Revoke event | No | No | Yes | No |
| PERMISSION_EXPIRED | Request new grant | Maybe / maybe / No | Expiry event | No | No | Yes | Expiry policy |
| POLICY_VERSION_MISMATCH | Re-evaluate after refresh | Maybe / maybe / No | Mismatch event | No | No | Yes | Invalidation rules |
| STEP_UP_REQUIRED | After valid proof | Yes / No / No | Step-up event | No | No | No | Scope/TTL |
| STEP_UP_INVALID | New proof | Yes / No / No | Denial | No | No | Maybe | Proof format |
| CHALLENGE_ALREADY_CONSUMED | Start new flow | No / maybe / maybe | Replay/duplicate | No | No | Maybe | Challenge mechanism |
| CHALLENGE_EXPIRED | New challenge | No / maybe / maybe | Expiry event | No | No | Maybe | Clock mechanism |
| REPLAY_DETECTED | No same evidence | Maybe / maybe / maybe | Security event | No | No | Yes | No |
| IDEMPOTENCY_CONFLICT | No same ID with changed payload | No / No / No | Conflict event | Yes for conflicting fingerprint only | No | No | Retention semantics |
| AUTHORIZATION_FAILED_AT_COMMIT | Reconcile same ID; reauthorize | Maybe / maybe / No | Commit denial | Policy-dependent | No | Yes | No |
| AUDIT_UNAVAILABLE | Retry after audit recovery | No / No / No | Incident metadata if safe | No | No | No | Audit mechanism |
| NOTIFICATION_OBLIGATION_FAILED | Retry delivery/obligation per commit status | No / No / No | Delivery failure | No | No | No | Delivery mechanism |
| RECOVERY_DEADLINE_NOT_MET | Retry after deadline | No / No / No | Recovery denial | No | No | No | Clock safety |
| CLOCK_SOURCE_UNSAFE | No until time evidence safe | No / No / No | Integrity event | No | No | No | Yes |
| AUTHORITY_EPOCH_UNKNOWN | No protected action | No / No / No | Integrity event if safe | No | No | Yes | Yes |
| STORAGE_UNAVAILABLE | Retry/reconcile same ID | No / No / No | Operational metadata if safe | No | No | Maybe | Failure semantics |
| TRANSITION_NOT_ALLOWED | Correct lifecycle; no blind retry | Maybe / maybe / maybe | Rejection event | No | No | Maybe | No |
| CONCURRENCY_CONFLICT | Refresh state; retry only same safe ID | No / maybe / No | Conflict event | No | No | Refresh affected cache | Linearization mechanism |

## G. Audit event catalog

Retention classes are symbolic: SECURITY, AUTHORITY, OPERATION, DELIVERY. Retention durations and storage mechanism are UNKNOWN. Correlation identifiers must not contain secrets.

| Event ID | Trigger | Required fields | Forbidden fields | Correlation | Retention | Fail closed / restart | Visibility / notification | Privacy |
|---|---|---|---|---|---|---|---|---|
| IDN-AUDIT-01 | Owner setup | event/request ID, opaque Owner ref, transition, result, UTC timestamp, policy version if applicable | All forbidden fields below | Required | AUTHORITY | Yes / durable | Safe owner result | Restricted metadata |
| IDN-AUDIT-02 | Owner lock/unlock/compromise/restore | Owner ref, from/to, reason class, evidence type, policy version | Secret proof, payload | Required | SECURITY | Yes / durable | Safe status | Restricted metadata |
| IDN-AUDIT-03 | Recovery start/deadline/complete/abort/mass revoke | recovery ref, Owner ref, transition, deadline result, evidence type, affected-object summary if approved | Recovery key, device secret, memory/chat | Required | SECURITY | Yes / durable | Durable notification obligation | Highly restricted metadata |
| IDN-AUDIT-04 | Enrollment lifecycle | enrollment ref, Owner/Device opaque refs, challenge result, signature evidence type, from/to | Raw challenge, private key, QR secret | Required | SECURITY | Yes / durable | Pending/approved/rejected status | Restricted metadata |
| IDN-AUDIT-05 | Device lifecycle | Owner/Device refs, from/to, reason class, child invalidation summary | Private key, credentials | Required | SECURITY | Yes / durable | Owner-safe state; notify per policy | Restricted metadata |
| IDN-AUDIT-06 | Session lifecycle | Owner/Device/Session refs, transition, expiry class, policy version, result | Open token, verifier secret, refresh secret | Required | SECURITY | Yes / durable | Generic session result | Restricted metadata |
| IDN-AUDIT-07 | Permission lifecycle | grant ref, Owner/Device/resource refs, scope, policy version, transition, evidence type | Prompt, chat payload, memory | Required | SECURITY | Yes / durable | Owner-safe grant state | Restricted metadata |
| IDN-AUDIT-08 | Operation lifecycle | operation/request ID, Owner/Device/Session/Permission refs, transition, result, policy version | Payload, prompts, model output, memory/chat | Required | OPERATION | Commit audit as required / durable receipt | Receipt only after commit | Metadata only |
| IDN-AUDIT-09 | Challenge/step-up replay or consume failure | evidence type, opaque ref, result class, correlation ID | Challenge/proof secret | Required | SECURITY | Durable where possible | Safe denial | Restricted metadata |
| IDN-AUDIT-10 | Notification obligation/delivery | obligation ID, source event ID, recipient class/ref, delivery status, attempts | Notification secrets/body content | Required | DELIVERY | Obligation durable; delivery separate | Safe delivery status | Restricted metadata |
| IDN-AUDIT-11 | Audit/authority/clock failure | subsystem class, transition ref, result, safe timestamp/source status | Any secret or user content | Required if channel available | SECURITY | Protected transition denied | Generic service failure | Restricted operational metadata |

Forbidden in every event: passwords, recovery keys, private keys, open session tokens, raw secret challenges, backup keys, credentials, owner memory content, chat payloads, prompts, model outputs and personal data beyond approved contract. Evidence is recorded by type/reference, never by secret value. Telemetry export is not enabled.

## H. Invariant mapping

C1 Identity: one active Owner per scope; Device belongs to one Owner; public key immutable per device identity; pending enrollment has no authority; revoked Device terminal.

C2 Session: Session binds Owner + Device + authority; validity depends on parents and policy; verifier-only storage; renewal cannot extend absolute expiry; revoked Session ID terminal; restart preserves expiry/revocation.

C3 Permission: exact scope/resource/device; deny by default; no implicit inheritance; step-up single-use and bound to Owner/Session/action/resource; cache is not authority.

C4 Operation: stable idempotent ID; commit-time authorization; effect + receipt atomic; no partial effect/false receipt; revoke/commit order deterministic.

C5 Audit: critical event atomic with transition; secrets/content redacted; audit failure fails closed; events durable by contract.

| Transition family | Required invariants |
|---|---|
| OWNER-01…07 | C1, C2, C3, C5; recovery/compromise also C4 |
| DEVICE-01…10 | C1, C2, C3, C5; revoke/expire also C4 |
| SESSION-01…08 | C1, C2, C3, C5; renewal preserves absolute expiry; revoke/invalidate also C4 |
| PERM-01…09 | C1, C2, C3, C5; revoke/expire also C4 |
| OP-01…08 | C1, C2, C3, C4, C5 |
| RECOVERY-01…05 | C1, C2, C3, C4, C5; old access cannot survive completion |

## I. Open questions register

| OQ ID | Question | Blocks coding | Blocks owner approval | Separate ADR | Proof gate | GLF-BLK / ADR |
|---|---|---|---|---|---|---|
| OQ-041-001 | Authority identity, fencing and authority epoch mechanism UNKNOWN | Yes for multi-instance/cutover | Yes for final mechanism | Likely | Yes | 041 / ADR-0010 |
| OQ-041-002 | Candidate 24-hour Recovery delay under clock rollback; exact policy value and clock safety UNKNOWN pending owner confirmation | Yes | Yes | Likely | Yes | 041 / none located |
| OQ-041-003 | Recovery evidence set without active devices UNKNOWN | Yes | Yes | Likely | Yes | 041 / ADR-0016 |
| OQ-041-004 | Permission policy-version invalidation rules UNKNOWN | Yes for final policy | Yes | Maybe | Yes | 041 / ADR-0013, ADR-0020 |
| OQ-041-005 | Audit unavailable mechanism UNKNOWN; fail-closed principle fixed | Yes | No for principle | Maybe | Yes | 041 / ADR-0010, ADR-0016 |
| OQ-041-006 | Durable notification obligation and delivery mechanism UNKNOWN | Yes for delivery implementation | Yes | Maybe | Yes | 041 / ADR-0008 |
| OQ-041-007 | Challenge storage/consumption detail UNKNOWN. Proposed GLF-BLK-041 draft records high-level considerations only. It does not select a persistence, locking, token, challenge, storage, concurrency or transaction mechanism. | Yes | Yes for final evidence | Maybe | Yes | 041 / Proposed GLF-BLK-041 |
| OQ-041-008 | Session token format and verifier storage details UNKNOWN | Yes | Yes | Maybe | Yes | 041 / ADR-0016 |
| OQ-041-009 | Step-up proof format/details UNKNOWN | Yes | Yes | Likely | Yes | 041 / ADR-0016 |
| OQ-041-010 | Planned same-identity Device key-rotation policy ACCEPTED (stable Device ID; old/new-key proof; 24-hour transition; old key active until commit; Sessions revoked at commit; eligible grants preserved; critical grants reapproved). Lost-old-key Option A ACCEPTED. Runtime transition IDs beyond existing revoke/enrollment, pending-rotation persistence, proof envelope, atomic commit, abort/rollback, concurrency/fencing and production authority remain UNKNOWN | Yes for implementation mechanics | Policy no; mechanisms yes | Separate ADR required for mechanisms | Yes | PR #1142 / Owner rotation evidence / ADR-0013 |
| OQ-041-011 | Android Ed25519 API 26–32 compatibility boundary UNKNOWN; BLOCK_REGISTRY records a scoped Bouncy Castle owner decision; existing owner decision unchanged; no implementation detail or provider selection in this contract | Yes for Android implementation | No for existing scoped choice | Existing gate | Yes | 048 / GLF-BLK-048 owner decision |
| OQ-041-012 | TLS pinning integration with Session/Device trust UNKNOWN; no certificate format selected | Yes for integration | Yes | Existing NEEDS_ADR | Yes | 020 / ADR-0013 |
| OQ-041-013 | Backup/restore interaction with revoked identity UNKNOWN | Yes | Yes | Maybe | Yes | Backup blocks / ADR-0008 |
| OQ-041-014 | Existing local identity migration to Mother Core UNKNOWN | Yes | Yes | Existing migration decision scope; mapping proof needed | Yes | 041, 042 / ADR-0010, ADR-0015 |
| OQ-041-015 | Core Lite dev/test boundary: rule fixed; detailed isolation evidence UNKNOWN | Yes for harness implementation | No for boundary | No unless boundary changes | Yes | 041 / ADR-0010, ADR-0011 |

**Reference discrepancy requiring owner confirmation:** Repository ADR index identifies ADR-0049 as Localization & Dynamic Layout, Proposed. GLF-BLK-041 draft and BLOCK_REGISTRY refer to “ADR-049” as Core-owned identity owner selection. These identifiers must not be treated as the same record without owner confirmation. This contract does not resolve the mismatch. Identity authority in this contract is grounded in accepted ADR-0010, ADR-0011, ADR-0012, compatible parts of ADR-0013, ADR-0016, ADR-0020, ADR-0026 and the GLF-BLK-041 draft. The exact controlling ADR ID for GLF-BLK-041 remains NEEDS_OWNER_DECISION.

## J. Validation plan

For each of the 47 transitions, the validation record must map applicable cases below; N/A requires rationale.

| Test | Required assertion |
|---|---|
| Positive | Valid role/evidence/preconditions produce only specified target state/effects |
| Negative | Wrong role, missing proof, invalid parent, wrong resource/scope or disallowed source state denied |
| Replay | Reused challenge/proof/recovery evidence/operation ID cannot create second effect |
| Concurrency | Section E races have only allowed observable result |
| Restart | State, revocations, consumed evidence, deadlines, receipts, tombstones and audit provenance persist |
| Clock rollback | Recovery delay and expiry do not shorten; unsafe time fails closed |
| Audit unavailable | Security-critical transition does not commit without mandatory audit |
| Notification failure | Obligation persists; delivery failure is separate |
| Client cache poisoning | Forged/stale Owner/Device/Session/Permission cache cannot authorize |
| Revoked parent | Locked/compromised Owner or revoked/suspended Device/Session/Permission blocks child operation |
| Policy mismatch | Stale policy cannot authorize transition or commit |
| Absolute expiry | Renewal never moves the initial absolute expiry ceiling; candidate absolute session expiry ceiling: 7 days from initial auth, pending owner confirmation |
| Step-up | Missing, expired, mismatched, consumed or replayed proof denied |
| Idempotency | Same ID/fingerprint one outcome; changed fingerprint conflicts |
| Partial failure | No partial effect, orphan grant/session or false receipt |

### Android
- API 26–32 Ed25519 compatibility evidence matrix and interoperability tests; no implementation selected.
- Explicit Owner confirmation for pairing; QR scan alone never creates trust.
- Revoked Device cannot self-restore Session.
- Outbox remains pending until Mother Core durable ACK; cannot claim authority.
- TLS pinning negative tests for wrong identity, mismatch and rotation; certificate format UNKNOWN.
- Offline cache cannot authorize server-side operations.

### Desktop
- Active-session badge is presentation, not Permission proof.
- Renderer/WebView has no direct authority through local SQLite or bearer credentials.
- CoreSupervisor lifecycle does not change authority or recreate revoked Sessions.
- Local loopback model endpoint cannot grant identity/permission/operation authority.
- Diagnostics redaction excludes all secrets and user content.

### Core Lite / Mother Core
- Core Lite is isolated dev/test harness; no production credentials or authority.
- Mother Core sole authority; no dual-write or fallback.
- Operation idempotency, durable ACK and tombstone anti-resurrection verified.
- Audit fail-closed and restart durability verified.
- Restore never resurrects revoked identities or old Sessions.

## K. Consistency check against accepted ADRs and block register

| Source | Verified repository state | Contract treatment |
|---|---|---|
| Mother Core sole authority | ADR-0010 Accepted; README/ADR index reaffirm | Consistent; normative |
| Core Lite dev/test only | ADR-0011 Accepted | Consistent; no authority/fallback |
| ADR-0013 | Accepted Owner→Device→Session→Permission→Operation, explicit pairing, Ed25519 PoP, scoped sessions; old Core Lite authority text superseded by ADR-0010 | Reuse only compatible requirements |
| ADR-0016 | Accepted password hashing and server Ed25519 verification boundary; no raw password/bearer token | No crypto implementation or dependency change |
| ADR-0020 | Accepted chat authority, per-message consent, device scopes, E2EE/privacy boundary | No chat authority or consent expansion |
| ADR-0026 | Accepted chat Bridge wire contract, device grants, idempotency, receipt after commit | No parallel wire contract |
| ADR-0049 | Actual ADR-0049 is localization/dynamic-layout, Proposed | Not identity authority; ADR-049 mismatch remains open |
| GLF-BLK-041 | REGISTERED in BLOCK_REGISTRY; associated draft remains Proposed | No status change |
| GLF-BLK-017 | REGISTERED Ed25519 device identity | Signing/PoP only, not encryption |
| GLF-BLK-018 | REGISTERED Android Keystore | Preserve platform key protection |
| GLF-BLK-019 | REGISTERED Windows DPAPI / Credential Manager | Preserve protected credential boundary |
| GLF-BLK-020 | REGISTERED TLS + pinning | Negative tests only; no certificate format |
| GLF-BLK-021 | REGISTERED durable Operation Log | Preserve idempotency, receipt, tombstone, commit semantics |
| GLF-BLK-022 | REGISTERED Android durable outbox | Pending request only; never authority |
| GLF-BLK-032 | REGISTERED chat E2EE/HPKE block; evidence gates remain | No implementation choice or scope expansion |
| GLF-BLK-048 | REGISTERED Android Ed25519 API 26–32 compatibility; registry records a scoped Bouncy Castle owner decision | Reference only; this contract selects no crypto provider, provider scope or minSdk change |

This table records requirement traceability only; it is not a complete conflict certification. The ADR-049 / ADR-0049 identifier mismatch remains unresolved. This consistency review does not replace DeepSeek control review.


### A. ADR reference clarification

- A reference discrepancy exists between the identifiers ADR-049 and ADR-0049.
- GLF-BLK-041 refers to ADR-049 as the Core-owned identity authority / owner-selection decision.
- The repository ADR index identifies ADR-0049 as Localization & Dynamic Layout, Proposed.
- The GLF-BLK-041 draft and BLOCK_REGISTRY refer to “ADR-049” as Core-owned identity owner selection.
- ADR-0049 and ADR-049 must not be treated as the same record without explicit owner confirmation.
- This contract does not correct, normalize or silently reinterpret the reference.
- This contract does not assert that ADR-0049 is the controlling ADR for GLF-BLK-041.
- Identity authority requirements in this contract are grounded in accepted ADR-0010, ADR-0011, ADR-0012, ADR-0013 (only compatible requirements), ADR-0016, ADR-0020, ADR-0026 and the GLF-BLK-041 draft.
- The exact controlling ADR ID for GLF-BLK-041 remains NEEDS_OWNER_DECISION.

### B. Owner decision queue

| ID | Question | Why executor cannot decide | What it blocks | Required decision format |
|---|---|---|---|---|
| OD-041-001 | Confirm which exact ADR GLF-BLK-041 references: ADR-049, ADR-0049 or another document | The controlling ADR identifier determines architectural traceability | Final contract traceability | owner decision / ADR correction / registry correction |
| OD-041-002 | Confirm whether this contract is sufficient input for a subsequent implementation ADR | The contract describes states and transitions but deliberately does not select mechanisms | Transition to coding stage | owner approval after DeepSeek review |
| OD-041-003 | Confirm disposition for remaining OQ-041-001…OQ-041-015 after accounting for accepted policy decisions: planned key rotation, lost-key Option A and Device grant classification are accepted; unresolved mechanisms remain UNKNOWN or require separate ADR | Security, persistence, notification, clock, proof and concurrency mechanisms remain unselected | Any later implementation ADR | Owner decision for each remaining question or explicit batch decision |
| OD-041-004 | Confirm whether candidate Owner Recovery delay (24h) and candidate absolute Session expiry (7 days) are accepted or remain candidates; do not conflate the separate accepted 24-hour Device key-rotation transition | No accepted ADR reference confirms the Recovery/Session values | Recovery/session policy baseline | Explicit Owner decision with accepted ADR reference, or candidate-value confirmation |

None of OD-041-001…004 is closed by this document or by the executor. PR #1128 and PR #1142 record separate Owner-accepted policy decisions; they do not close the remaining ADR, recovery-delay, session-expiry or implementation-mechanism blockers.

### C. Traceability to accepted decisions

The references below are requirement references only. They do not grant implementation approval or expand the referenced decisions.

| Contract block | Requirement reference | Traceability boundary |
|---|---|---|
| Mother Core sole authority | ADR-0010 / ADR-0011 / owner decision | Authority requirement only; no implementation mechanism |
| Core Lite dev/test harness | ADR-0010 / ADR-0011 | Harness boundary only; no production authority |
| Operation ID, idempotency, durable ACK, tombstones | ADR-0012 | Existing operation-contract requirements only |
| Device pairing, Ed25519, Sessions | ADR-0013 | Compatible requirements only; historical local-authority wording is superseded where it conflicts with ADR-0010 |
| Stage 1 Owner authentication cryptography | ADR-0016 | Requirement boundary only; no crypto mechanism or provider selection |
| Android chat authority, consent, E2EE key lifecycle | ADR-0020 | Requirement boundary only; no chat authority or key-lifecycle implementation selection |
| Chat Bridge wire contract | ADR-0026 | Existing wire-contract requirements only; no parallel contract |
| Planned Device key rotation | Owner decision evidence dated 2026-12-17 | Policy accepted; persistence/proof/commit mechanism remains unselected |
| Lost-old-key Option A | Issue #1101 / merged PR #1142 | Owner-accepted; existing revoke then normal new-Device enrollment; no transfer |
| Device grant classification | Merged PR #1128 | Owner-accepted exact scope classes; no new permission model |
| Central identity owner selection | GLF-BLK-041 | Exact controlling ADR ID unresolved; OD-041-001 remains open |
| Android Ed25519 compatibility | GLF-BLK-048 | Compatibility requirement only; no implementation selection |
| TLS pinning | GLF-BLK-020 (NEEDS_ADR) | Requirement only; no implementation selection |
| Chat E2EE / HPKE | GLF-BLK-032 (NEEDS_ADR) | Requirement only; no implementation selection |

Traceability confirms requirement alignment only. It does not certify implementation readiness, persistence design, cryptographic mechanism selection, or production readiness.

### D. Non-implementation statement

- This document is not an ADR.
- This document does not change accepted ADR status.
- This document does not change BLOCK_REGISTRY status.
- This document does not authorize code.
- This document defines contract requirements for later DeepSeek control review and owner decision.

It does not select a database, schema, persistence provider, lock mechanism, isolation level, token format, cookie/header format, challenge encoding or storage, signature envelope, crypto library/provider, HPKE implementation, TLS pinning implementation, audit storage, notification delivery mechanism, clock source, clock-safety mechanism, backup-key custody, fencing mechanism or authority-epoch mechanism. Each remains UNKNOWN / NEEDS_OWNER_DECISION unless traceable to a separate accepted owner decision; no such selection is made by this contract.


### File and diff metrics

Metrics are intentionally not pinned in this draft. Generate exact line/diff/file metrics from the final v0.2 commit immediately before the deferred DeepSeek dispatch.

## L. Definition of Done

- [x] Stable IDs for all 47 requested transitions.
- [x] Allowed/forbidden initiator, preconditions and postconditions mapped.
- [x] Evidence, transaction, race, failure and audit requirements documented.
- [x] Unknown mechanisms marked UNKNOWN / NEEDS_OWNER_DECISION.
- [x] No implementation mechanism, persistence provider or database choice introduced.
- [x] No ADR or BLOCK_REGISTRY status changed.
- [x] Owner-accepted planned Device key-rotation policy, lost-key Option A and exact Device grant classes are reflected without selecting mechanisms.
- [x] The 24-hour key-rotation transition is explicitly distinguished from the unaccepted 24-hour Owner recovery-delay candidate and unaccepted 7-day Session expiry candidate.
- [ ] All source downloads, nested license/dependency reviews, component integrations, duplicate checks and platform compatibility checks are complete.
- [ ] DeepSeek control review is performed on the exact final contract and full integration evidence after those gates are complete; an actual verdict is recorded.
- [ ] Owner resolves remaining ADR and policy questions where required.

## M. PR description template

Type: Documentation / contract design only.

Scope: GLAFIRA 041 identity transition suite — IDs, authorization/evidence matrices, transaction boundaries, race outcomes, failure taxonomy, audit catalog, invariants, open questions, consistency review and validation plan.

Files changed:
- docs/architecture/contracts/identity-transition-contract-suite-v0.2.md

Not changed: application code; migrations; persistence provider; Database adapter; dependencies; lockfiles; CI; branch protection; required-ci; release signing; ADR status; BLOCK_REGISTRY status; production UI; Android; Desktop; Core Lite.

Authority: Mother Core remains sole authority. Core Lite remains dev/test harness only. No second authority or dual-write.

Privacy: no secrets or owner content included. Audit forbids passwords, recovery keys, private keys, open session tokens, owner memory, chat payloads, prompts, model outputs and credentials.

Security: no persistence, database, token, lock, challenge, fencing, authority epoch, key-storage, notification-delivery or clock-safety mechanism selected.

Open questions: unresolved mechanisms and ADR-049 / ADR-0049 discrepancy remain UNKNOWN / NEEDS_OWNER_DECISION.

Rollback: remove this Markdown file; no runtime or migration impact.

Definition of Done: all transitions have IDs and rules; critical races and audits covered; unknowns explicit; no accepted ADR or registry status changed. This draft does not claim that DeepSeek review has passed. No PR may be opened until all source acquisition/integration gates are complete and an actual DeepSeek verdict is recorded; provisional alternate review is not a substitute.

## N. Rollback / removal

Remove this single Markdown file from the documentation branch/PR. No runtime, data, migration, adapter, dependency or deployment state is affected. Do not revert unrelated commits.

## O. Constraint attestation

| Constraint | Result |
|---|---|
| Code, migrations, backup implementation | Not changed |
| Persistence provider / Database adapter | Not changed or selected |
| Dependencies, lockfiles, CI, branch protection, required-ci | Not changed |
| ADR / BLOCK_REGISTRY statuses | Not changed |
| Production UI, Android, Desktop, Core Lite code | Not changed |
| Second authority, dual-write, cloud fallback, external model egress, telemetry export | Not introduced |
| Secret/user-content logging | Prohibited by contract; no runtime logging changed |
| Android minSdk / global Bouncy Castle provider | Not changed; no provider implementation selected by this contract |
| Stage 1 / Stage 2 | Not mixed; labels remain architecture/deployment metadata |
| Unknown mechanisms | Explicitly UNKNOWN / NEEDS_OWNER_DECISION |

## P. Explicitly not done

No code, migrations, schemas, API endpoints, dependencies, crypto implementation, persistence selection, locks, token/challenge formats, fencing/epoch, key storage, notification delivery or clock-safety mechanism. No ADR/registry status changes. No production-readiness claim. No runtime tests. DeepSeek review has not been performed or simulated. The accepted policy decisions listed above do not authorize implementation; no additional Owner decision is inferred.

## Q. DeepSeek dispatch note

- DeepSeek control review: NOT_PERFORMED.
- Provisional alternate review: PROVISIONAL_ALTERNATE_REVIEW: REQUIRED_FIXES.
- This provisional review is NOT_DEEPSEEK_REVIEW and is not a substitute for an actual DeepSeek verdict.
- The exact controlling ADR ID and remaining owner blockers remain open; the accepted policy decisions are listed at the top of this contract.
- No PR is authorized by this document.
- PR creation remains blocked until all source acquisition/integration gates are complete and an actual DeepSeek verdict is attached. Provisional alternate review cannot substitute.

### DeepSeek control review packet

Branch: docs/identity-transition-suite-v0.2-20261218
File: docs/architecture/contracts/identity-transition-contract-suite-v0.2.md
Commit: final commit SHA is supplied in the accompanying owner brief; dispatch only that exact SHA.
Metrics: intentionally not pinned in this draft. Generate exact line/diff/file metrics from the final v0.2 commit immediately before the deferred DeepSeek dispatch.
DeepSeek review status: NOT_PERFORMED.
Provisional alternate review status: REQUIRED_FIXES on prior dump; post-fix independent re-review: NOT_PERFORMED. Provisional alternate review is not DeepSeek control review.
Scope: review contract semantics, traceability, authorization/evidence matrices, race outcomes, failure taxonomy, audit obligations, idempotency, recovery/session candidate values, and implementation-boundary wording.

Owner blockers (remaining OPEN):
- OD-041-001 — confirm exact controlling ADR identifier/artifact for GLF-BLK-041.
- OD-041-002 — confirm whether this contract is sufficient input for a subsequent implementation ADR.
- OD-041-003 — disposition OQ-041-001…015 individually or by explicit batch decision.
- OD-041-004 — confirm whether candidate Recovery delay (24h) and candidate absolute Session expiry (7 days) are accepted owner policy or remain candidates.

Open questions: all remaining OQ items stay OPEN / UNKNOWN / NEEDS_OWNER_DECISION. OQ-041-010 policy disposition is accepted; its implementation mechanisms remain UNKNOWN.

Exact request to reviewer:
“Perform an independent control review of this identity transition contract. Check the Owner → Device → Session → Permission → Operation model; authorization and evidence boundaries; transition completeness; race and failure outcomes; audit fail-closed requirements; notification obligation versus delivery; idempotency fingerprint behavior; recovery and session expiry candidate values; ADR traceability; and all implementation-selection boundaries. Identify contradictions, missing states, unsafe trust restoration, false receipts, secret exposure, and any normative implementation mechanism not supported by an accepted owner decision. Return an explicit verdict in the form STATUS: OK or STATUS: REQUIRED_FIXES, with exact file/section references and residual risks. Do not infer that this packet or any provisional alternate review is a DeepSeek verdict.”

Hard restriction: no PR or implementation until source acquisition/integration gates are complete and an actual DeepSeek verdict is attached. No executor may simulate, infer or claim the DeepSeek verdict.

Provisional alternate review is not DeepSeek control review. DeepSeek control review has not been performed. This packet requires an actual independent DeepSeek control review.
