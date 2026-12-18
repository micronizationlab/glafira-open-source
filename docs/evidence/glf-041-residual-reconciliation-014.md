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

## 2. Device grant inventory — source verified; classification pending Owner acceptance

Merged PR #1128 verified the current source allowlist and grant persistence:

| Scope | Source meaning | Owner-managed grant | Proposed rotation classification |
|---|---|---:|---|
| `device:session:self` | Default self-session scope | No | BASELINE |
| `device:operations:write` | Allows Device-originated operation submission; requires a live `device_operation_grants` row | Yes | CRITICAL — explicit Owner reapproval |
| `device:projects:read` | Read-only shared project access; requires a live `device_shared_read_grants` row | Yes | NON-CRITICAL — preserve only while still live and policy-valid |

The optional-scope allowlist is closed; unknown/future scopes are rejected by the current validation path and must fail closed in any future rotation implementation.

**Important distinction:** the classification of `device:operations:write` as CRITICAL and `device:projects:read` as NON-CRITICAL is a proposal in merged PR #1128, not an Owner-approved decision. Do not implement grant carry-forward until the Owner explicitly accepts or amends that mapping.

Lost-key Option A is stricter: no grants transfer automatically to the new Device, including read-only grants. The proposed non-critical preservation applies only to planned same-identity rotation when both old-key and new-key proofs are available.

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
- **Step-up:** risk model C is accepted. The per-action proposal remains unaccepted: action tier, factor, freshness, TTL, binding, replay/consumption and failure semantics still require Owner acceptance. No generic runtime is authorized.
- **Planned Device rotation:** stable Device ID, old+new-key proof, 24-hour transition, old key active until commit, session revocation at commit and critical-grant reapproval remain the accepted direction. Runtime state machine, exact operation allowlist, accepted critical-grant mapping and commit boundary remain open.
- **Production authority/persistence:** database, transaction model, production authority, epoch, fencing and multi-instance semantics remain unselected. Do not select PostgreSQL.
- **DeepSeek:** technical control review remains NOT_PERFORMED. No DeepSeek approval is inferred.

## 5. Current disposition

- Lost-old-key Owner policy choice: **RESOLVED — Option A**.
- Device grant classification: **SOURCE INVENTORY VERIFIED; OWNER ACCEPTANCE PENDING**.
- Android TLS component: **SELECTED — OkHttp CertificatePinner**; exact trust inputs and source-only validation permission absent.
- Core Lite Audit/Notification slices: implemented within their recorded local boundaries; production durability/delivery remains open.
- GLAFIRA 041: **INCOMPLETE**.
- 047 and 042 remain paused.

This delta supersedes only earlier statements that the Option A policy choice or the source inventory/Android TLS component selection are unknown. It does not supersede historical evidence or close the remaining implementation/production gates.

## 6. Desktop integration and OSV security evidence — 2026-12-18

PR #1140 merged at `7b7f4ce207cc27a0df06f612d0bebae5b179a402`. The official Store/Window State integration persists only allowlisted non-sensitive navigation state and window position/size/maximized state; VISIBLE, Owner credentials, sessions, recovery material, device secrets, policy and authority state remain excluded. This closes only the Desktop UI preference/window-state task, not Mother Core identity, session, production persistence or authority.

The separate OSV scan for PR #1140 failed. Its 197 raw result records reduce to 84 unique package/version/advisory triples across 83 unique advisory IDs. The current Core Lite findings include `cryptography==46.0.5` (11 advisory IDs) and `setuptools==80.9.0` (3 advisory IDs). PR #1152 records the evidence-backed follow-up remediation plan; it is not a dependency fix and does not make the OSV scan green.

The Desktop Rust SBOM reports `zip==4.6.1` with nine advisories, while the exact PR #1140 Cargo.lock contains `zip==9.4.1`; regenerate the SBOM before treating those nine records as current runtime exposure. Android Gradle findings remain separate and include Guava, protobuf-java, Commons IO, Netty, Commons Compress, jose4j, Bouncy Castle, JDOM and Kotlin Gradle Plugin.

The successful PR #1140 `required-ci`, DCO, Contract Compatibility and Soft CI checks do not waive the separate OSV findings.

