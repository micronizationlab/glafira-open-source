# ADR-0013 — Device Pairing and Session Model

- **Status:** Accepted by project owner
- **Date:** 2026-12-06
- **Decision owner:** Repository owner
- **Related:** ADR-0010–ADR-0012

## Context and requirements

Android connects to Windows Core Lite over a local network. LAN presence is not trust. Enrollment, session issuance, permissions and revocation must be explicit and migrate to central Mother identity in Stage 2.

## Decision

Use **Owner → Device → Session → Permission → Operation**.

- **Owner:** local owner authority established during Core Lite first-run setup. Only owner approves enrollment, revocation and privileged scopes.
- **Device:** each installation creates a random installation ID and Ed25519 signing key pair. Private key remains in platform-protected storage and is never exported in plaintext.
- **Pairing:** owner initiates in Desktop; Android scans a short-lived QR challenge containing Core Lite endpoint, one-time nonce, expiry and server certificate/public-key fingerprint. QR contains no reusable session token or private key. Both sides prove key possession and verify channel identity.
- **Session:** Core Lite issues short-lived revocable sessions bound to owner, device and scopes. Renewal requires device-key proof. Tokens remain in protected storage and never enter logs or models.
- **Permission:** default deny; typed action/resource scopes with expiry and risk class. Pairing grants no blanket access.
- **Operation:** Core Lite authenticates the session and rechecks permission/domain policy at execution and commit. Queued operations are reauthorized on reconnect.

Use encrypted authenticated transport (TLS) with pairing-time certificate/key pinning. Ed25519 is for signatures/proof of possession, not encryption. Expose only the Bridge API, never shell, filesystem or database endpoints. Revocation is authoritative at Core Lite; an offline device cannot learn a new revocation, so it cannot perform server-authoritative operations until reconnect. Audit records decisions but never secret values.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence |
|---|---|---|---|
| QR + Ed25519 identity + short-lived sessions | Explicit consent, device attribution, revocation | Requires nonce/key/expiry handling | Selected |
| Shared static password/API key | Easy | Reusable secret; poor revocation | Rejected |
| Trust LAN peers | Minimal setup | LAN is not identity boundary | Rejected |
| Defer security to Stage 2 | Faster demo | Unsafe network link and migration debt | Rejected |

## Component and license evidence

Ed25519 is specified in RFC 8032. Use a maintained audited implementation selected at implementation time. Android Keystore and Windows DPAPI/Credential Manager protect device keys. TLS protects transport. No custom cryptography. Exact library/version/license and transitive dependencies require review before adoption.

## Consequences

**Positive:** explicit enrollment/revocation; scoped permissions; local identity can migrate to Mother.

**Trade-offs:** pairing/recovery is more involved; offline devices cannot receive immediate revocation; key loss requires owner-authorized re-enrollment.

**Security/privacy:** no private key, recovery material or bearer token in QR, prompt, log or sync payload; single-use expiring nonce; rate-limit pairing; discovery never grants trust.

**Accessibility:** provide manual endpoint/fingerprint fallback and clear pairing/revocation states.

**Cost/performance:** lightweight cryptographic operations; no external identity provider required.

## Validation and acceptance criteria

Test valid/invalid pairing, wrong fingerprint, expired/replayed nonce, unauthorized enrollment, key loss, session expiry, scope denial, revocation, queued-operation reauthorization, LAN spoofing and TLS downgrade. Verify private keys never leave protected storage.

## Migration and exit strategy

Keep identity interfaces independent of local storage. Stage 2 migrates enrollment/revocation to Mother identity, retains valid public-key identity, rotates sessions and reissues scopes. Never migrate session tokens as durable identity.

## Approval

- Owner decision: Explicitly approved with the audit recommendations on 2026-12-06.
- Conditions: Architecture only; does not claim pairing or cryptographic storage is implemented.
