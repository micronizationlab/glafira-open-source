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
