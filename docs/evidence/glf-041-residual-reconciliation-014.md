# GLAFIRA 041 — controlling residual reconciliation delta 014

**Date:** 2026-12-18
**Scope:** Device grant classification and Android Bridge TLS input readiness
**Status:** Evidence reconciliation only; no runtime authorization.

## 1. Device lost-key policy — accepted

Issue #1101 records the Owner's explicit acceptance of **Option A**:

- If the old Device key is lost, inaccessible or suspected compromised, abort planned rotation; never bypass old-key proof.
- Revoke the old Device only through the existing `device.revoke` contract: fresh Owner password, one-time proof, Owner-session/action/exact-Device binding, 60-second TTL.
- Re-enroll through normal pairing and Owner approval with a new Device ID.
- Transfer no old sessions, grants or identity aliases automatically.
- Revoke and new enrollment are separate lifecycle events.

This closes the lost-old-key policy choice only. It does not implement planned rotation or prove production authority/persistence.

## 2. Device grant inventory — source verified; classification Owner-accepted

Merged PR #1128 verified the current source allowlist and grant persistence:

| Scope | Source meaning | Owner-managed grant | Owner-accepted planned-rotation classification |
|---|---|---:|---|
| `device:session:self` | Default self-session scope | No | BASELINE |
| `device:operations:write` | Allows Device-originated operation submission; requires a live `device_operation_grants` row | Yes | CRITICAL — explicit Owner reapproval |
| `device:projects:read` | Read-only shared project access; requires a live `device_shared_read_grants` row | Yes | NON-CRITICAL — preserve only while still live and policy-valid |

The optional-scope allowlist is closed; unknown/future scopes are rejected by the current validation path and must fail closed in any future rotation implementation.

**Owner-confirmed classification:** `device:operations:write` is CRITICAL and requires exact Device/scope Owner reapproval after planned same-identity rotation; `device:projects:read` is NON-CRITICAL and may be preserved only while live, unexpired and valid under the current policy revision. Unknown and future grants fail closed. PR #1174 reconciles this policy in the repository evidence; the Owner reconfirmed it on 2026-12-18.

Lost-key Option A is stricter: no grants transfer automatically to the new Device, including read-only grants. The accepted non-critical preservation rule applies only to planned same-identity rotation when both old-key and new-key proofs are available.

## 3. Android Bridge TLS — selected component, inputs still absent

Merged PR #1127 confirms the Owner-selected component is **OkHttp CertificatePinner**, using SHA-256 SPKI pins for the current and backup keys, while preserving normal platform certificate-chain validation and hostname verification.

The existing Android source still uses `HttpsURLConnection` and a custom `X509TrustManager` that compares a SHA-256 digest of the leaf certificate DER bytes. That is not equivalent to OkHttp SPKI pinning.

The following are still **OWNER_INPUT_REQUIRED**:

1. Exact canonical production Bridge DNS hostname.
2. Authenticated current SPKI pin in OkHttp `sha256/<base64>` form.
3. Authenticated backup SPKI pin and evidence that its private key is controlled and available.
4. Bounded overlap duration and start/expiry conditions.
5. Approved source/configuration provenance for the hostname and pins.
6. Explicit permission for the source-only validator and its acceptance evidence.

Until these inputs are supplied, do not invent pins or hostnames, migrate the runtime, change Android dependencies/lockfiles, or run an Android build. No production handshake or hostname-verification claim is made.

## 4. Other GLAFIRA 041 gates — unchanged

- **Audit / Notifications:** the accepted retention, access, legal-hold, redacted-export, event-time recipient snapshot, polling, retry, expiry and acknowledgement policies have Core Lite implementation evidence. Production durability/delivery guarantees remain blocked on an unselected production authority/persistence/transaction boundary.
- **Step-up:** risk model C is accepted. PR #1175 reconciles all seven current Mother Core API modules. The Owner has decided `owner.model.generate` remains Owner-session-only and OUT OF STEP-UP SCOPE; no tier or action-bound proof factor is assigned. Per-action tier, factor, freshness, TTL, target binding, replay/consumption and failure semantics for the remaining actions remain unaccepted. No generic runtime is authorized.
- **Planned Device rotation:** stable Device ID, old+new-key proof, 24-hour transition, old key active until commit, session revocation at commit and critical-grant reapproval remain the accepted direction. The grant classification is now Owner-confirmed; runtime state machine, exact operation allowlist and commit boundary remain open.
- **Production authority/persistence:** database, transaction model, production authority, epoch, fencing and multi-instance semantics remain unselected. Do not select PostgreSQL.
- **DeepSeek:** technical control review remains NOT_PERFORMED. No DeepSeek approval is inferred.

## 5. Current disposition

- Lost-old-key Owner policy choice: **RESOLVED — Option A**.
- Device grant classification: **OWNER-ACCEPTED via PR #1155**.
- Android TLS component: **SELECTED — OkHttp CertificatePinner**; exact trust inputs and source-only validation permission absent.
- Core Lite Audit/Notification slices: implemented within their recorded local boundaries; production durability/delivery remains open.
- GLAFIRA 041: **INCOMPLETE**.
- 047 and 042 remain paused.

This delta supersedes only earlier statements that the Option A policy choice or the source inventory/Android TLS component selection are unknown. It does not supersede historical evidence or close the remaining implementation/production gates.


## 6. Current security and route-coverage evidence (2026-12-18)

- PR #1152 records Core Lite OSV remediation planning only. Dependency pins, lockfiles and SBOMs are not yet remediated; the OSV failure remains open.
- PR #1175 completes source-route coverage inventory across seven Mother Core API modules. The subsequent Owner decision in PR #1184 sets `owner.model.generate` to Owner-session-only and OUT OF STEP-UP SCOPE; no Step-up tier or factor is assigned.
- PR #1174 records the Owner-confirmed Device grant mapping. Lost-key Option A remains no-transfer to a newly enrolled Device ID.
- Android TLS trust inputs and production authority/persistence boundaries remain Owner-input or architecture decisions; no hostname, pin, database, writer topology, transaction or fencing choice is invented.


- Owner decision (2026-12-18): `owner.model.generate` remains under existing Owner-session authentication only; mandatory Step-up is out of scope for this route. No tier or proof factor is assigned. Existing session validity/expiry/revocation and bounded request/Model Router controls remain.

## 7. Current controlling evidence reconciliation — after PRs #1184, #1188, #1195 and #1198 (2026-12-18)

- PR #1184 records the Owner decision that `owner.model.generate` remains Owner-session-only and OUT OF STEP-UP SCOPE. PR #1188 reconciles the stale pending-decision wording. The remaining per-action Step-up matrix is still unaccepted; no generic Step-up runtime is authorized.
- PR #1195 updates Core Lite `cryptography` to 51.0.1 and `setuptools` to 84.2.1 in the package metadata and lockfiles, with exact hashes and upstream license texts. PyPI provenance exists for cryptography 51.0.1; setuptools 84.2.1 has no PyPI provenance. Do not conflate hashes with provenance.
- PR #1198 refreshes and validates the four CycloneDX 1.7 SBOMs from the committed lockfile inputs. The generator did not install dependencies or run application builds.
- The exact-head OSV scan for the refreshed SBOM still fails on 149 Maven advisory matches across 15 Android Gradle package coordinates. The emitted findings do not list the remediated Core Lite cryptography/setuptools versions. This is not a repository-wide OSV-clean result; Android dependency remediation and Android builds remain outside this task.
- The Owner-confirmed Device grant mapping and lost-old-key Option A remain unchanged. Planned Device public-key rotation runtime remains open.
- Android TLS remains blocked on the canonical hostname, authenticated current/backup SPKI values, overlap/provenance and permitted no-build validation. No pins or hostname are invented.
- Audit/Notifications implementation evidence remains Core Lite-only; production durability, delivery, authority, persistence and transaction guarantees remain open and unselected.
- Production database, authority epoch, fencing and multi-instance decisions remain unselected. Do not choose PostgreSQL.
- PR #899 remains Draft and frozen. 047 and 042 remain paused.

**Current disposition:** GLAFIRA 041 remains INCOMPLETE; DeepSeek control review NOT_PERFORMED. This delta is evidence reconciliation only; no runtime, dependency, Android/Windows build, workflow or architecture mechanism is changed.


## 8. Owner decision and Core Lite closure — 2026-12-18

The Owner has explicitly decided that **Core Lite audit and notification durability is sufficient for GLAFIRA 041**. Production durability, delivery guarantees and production transaction/authority decisions are a separate later stage; they are not 041 acceptance criteria. This decision does not select a production database, authority topology, epoch, fencing or multi-instance model.

### 8.1 OQ-041-005 — Audit: CLOSED FOR CORE LITE

Source evidence on current main:

- `apps/mother-core/src/glafira_core/audit.py` provides the SQLite-backed AuditJournal with an explicit metadata allowlist and forbidden sensitive-data fields.
- Audit events are append-only at the database level: update/delete triggers reject mutation.
- Retention is explicit in Core Lite: SECURITY and OPERATION 365 days, DELIVERY 90 days, AUTHORITY seven calendar years.
- Reader policy is enforced: Owner and an actively granted Security Auditor may read; only Owner may export redacted records; legal holds are Owner-only and audited.
- Audit writes accept the caller's SQLite connection so the audit event shares the source operation transaction. Storage failure propagates and prevents the caller's transaction from reporting success.

Focused evidence in `apps/mother-core/tests/test_audit.py` includes durable append-only behavior, caller-transaction rollback, storage-insert failure, rejection of sensitive/unallowlisted metadata, auditor grant/revoke and read access, Owner-only export/legal hold, retention boundaries and preservation of held events.

**Disposition:** OQ-041-005 is CLOSED for the Core Lite implementation and test boundary. This is not a claim of production storage durability, external tamper resistance, production access control or multi-instance atomicity.

### 8.2 OQ-041-006 — Notifications: CLOSED FOR CORE LITE

Source evidence on current main:

- `apps/mother-core/src/glafira_core/notifications.py` provides a SQLite-backed notification obligation/outbox.
- Recipient identity is snapshotted from trusted Devices at the source-event transaction boundary; a later Device is not backfilled into an earlier event.
- The source-event marker and per-Device obligations are idempotent; delivery and acknowledgement are distinct states.
- Polling is bounded, retry uses capped exponential backoff with jitter, unacknowledged obligations expire after seven days, and revoked Devices are terminally excluded.
- Approved generic message templates and opaque references prevent free-form sensitive message content.
- The application lifespan initializes the outbox before the Core Lite app becomes ready.

Focused evidence in `apps/mother-core/tests/test_notifications.py` includes immutable event-time recipient snapshots, idempotency, delivery/ack separation, exact Device scoping, expiry, revoked-device behavior, safe-message rejection, source-transaction rollback, retry behavior and injected recipient-insert failure that rolls back the source marker and all obligations.

**Disposition:** OQ-041-006 is CLOSED for the Core Lite implementation and test boundary. This is not a claim of production push delivery, cross-instance scheduling, external provider delivery or production durability.

### 8.3 041 boundary after this decision

- Audit and Notifications no longer block 041 on production durability.
- Existing Core Lite behavior and tests remain the acceptance basis; no new database or delivery mechanism is introduced by this evidence update.
- Production authority/persistence remains OPEN and unselected. SQLite remains a Core Lite candidate only; PostgreSQL, authority epoch and fencing are not selected.
- This closure does not close Step-up action coverage, planned Device public-key rotation, Android TLS owner inputs, or any other residual 041 item.
- No Android/Windows build, protected issue/path, branch protection, required-ci, RRS, Voice, P0/P1/P2, CANDIDATE or GAP_CODE boundary is changed.
