# GLAFIRA 041 — Owner-accepted per-action Step-up matrix v0.2

**Status:** Owner decision recorded 2026-12-18; policy mapping for Core Lite implementation.
**Authority:** Mother Core remains the sole authority. Core Lite is the local development/test harness only.
**Scope:** This document classifies Owner-controlled actions under the Owner-approved R0–R3 model. It does not select production persistence, authority, fencing or transaction topology.

## 1. Owner-approved levels

| Level | Required authorization |
|---|---|
| R0 | Valid Owner session only |
| R1 | Owner authorization plus an independently authenticated, active Security Auditor co-authorization |
| R2 | Owner authorization plus fresh action-bound Step-up proof |
| R3 | Owner authorization plus fresh action-bound Step-up proof and a second independent factor |

The second factor at R3 must be distinct from the Owner password/session proof. A second copy of the same credential, another session token, or a client assertion is not a second factor. Until a supported independent factor is provisioned and verified, R3 actions fail closed; they must not silently downgrade to R2.

POST /owner/v1/model/generate is explicitly R0 and remains OUT OF STEP-UP SCOPE, per the Owner decision recorded in PR #1184. Existing Owner-session validity, expiry, revocation, request bounds and Model Router controls continue to apply.

## 2. Action classification

| Action family / operation | Level | Enforcement intent |
|---|---:|---|
| Owner read-only status, ordinary authenticated navigation and non-sensitive read operations | R0 | Existing Owner session; no generic Step-up challenge |
| POST /owner/v1/model/generate | R0 | Explicit Owner-session-only exception; never assign a Step-up tier |
| Owner task create/update and non-destructive queue operations | R0 | Existing Owner session and existing operation-specific validation |
| Read audit records | R1 | Owner plus active Security Auditor co-authorization for the protected audit-review action; ordinary auditor read remains subject to the existing auditor grant |
| Redacted audit export | R1 | Owner plus active Security Auditor; export remains redacted and bounded |
| Place/release audit legal hold; grant/revoke Security Auditor access | R1 | Owner plus a distinct active Security Auditor; record both principals in the audit event |
| Change Device business grants, including device:operations:write and device:projects:read | R2 | Fresh proof bound to action, exact Device ID, Owner session and policy revision |
| Revoke a trusted Device | R2 | Preserve the existing fresh-password, one-use, 60-second action-bound proof contract |
| Start/commit planned Device public-key rotation | R2 | Fresh proof bound to stable Device ID, old/new key fingerprints and exact transition |
| Change permission/policy grants or access-control settings | R2 | Fresh proof bound to the exact affected scope/resource and policy revision |
| Rotate Owner recovery key or change Owner credential | R3 | Fresh Step-up plus an independent second factor; invalidate affected recovery/session material at the same commit boundary |
| Activate a verified backup restore or destructive rollback of identity state | R3 | Fresh Step-up plus independent second factor; never infer authority from restored client state |
| Irreversible purge of Owner identity, audit or protected memory data; disable core security controls | R3 | Fresh Step-up plus independent second factor and explicit target binding |

This table is the implementation classification for the current 041 action surface. New destructive or authority-changing Owner actions default to R2 pending explicit classification; actions that replace Owner credentials, recovery authority, or irreversibly destroy protected state default to R3. No action may be silently treated as R0 because its current endpoint lacks a Step-up hook.

## 3. Proof requirements for R2 and R3

- Proof is one-use, short-lived, and bound to the exact Owner session, action identifier, exact target/resource, and current policy revision.
- A proof cannot be reused for another target, another action, another session, or a later policy revision.
- Proof issuance and proof consumption are separate from authorization: the protected operation rechecks the active Owner session, current grants and current policy at its commit boundary.
- Proof consumption and the protected state transition must share the same Core Lite transaction. If the proof is invalid, expired, replayed, misbound, stale, or unavailable, there is no state effect and no success receipt.
- R3 additionally verifies an independent second factor at the same operation boundary. Missing, unavailable, invalid, replayed or mismatched second-factor evidence fails closed.
- Never log or audit raw passwords, tokens, proofs, second-factor secrets, private keys, recovery keys, prompts or owner content. Audit only bounded allowlisted metadata and opaque references.

## 4. R1 dual-control requirements

- Owner and Security Auditor must be distinct principals.
- Security Auditor must have an active, explicitly Owner-granted auditor identity at authorization and commit.
- The audit event records both opaque principal references, action, target reference, outcome and policy revision; it never records credentials or proof material.
- A Security Auditor cannot self-grant, self-revoke or substitute for the Owner.
- If no independently authenticated Security Auditor is available, R1 actions fail closed. They do not downgrade to R0 or R2.

## 5. Implementation boundary and exclusions

- Implement and test the action classification in Core Lite only.
- Keep existing Owner-session authentication and the explicit R0 model-generation exception.
- Do not select PostgreSQL, production persistence, authority epoch, fencing, multi-instance behavior or production transaction guarantees.
- Do not change Android TLS, Android Ed25519 anomaly, P0/P1/P2, CANDIDATE, GAP_CODE, branch protection, required-ci, RRS, Voice, Android/Windows builds, or PR #899.
- This policy does not claim that generic Step-up runtime, an independent second-factor provider, or R1 dual-control runtime already exists. Those require separate implementation and evidence.

## 6. Acceptance evidence

- Every current Owner mutation route is mapped to exactly one level or explicitly excluded as a separate protocol.
- Tests cover wrong level, missing factor, wrong target, wrong session, stale policy revision, expiry, replay, race at commit, and no-effect/no-receipt failure behavior.
- R0 POST /owner/v1/model/generate remains Owner-session-only.
- Core Lite checks pass on the exact PR head. Production authority and Android/Windows builds are not part of this task.
