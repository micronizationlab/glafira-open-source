# GLAFIRA 041 — Android Bridge TLS pinning implementation evidence

**Governing issue:** #909  
**Related owner-selected direction:** `docs/architecture/adr/drafts/GLF-BLK-020-tls-pinning.md`  
**Snapshot:** 2026-12-17  
**Status:** PAIRING/SESSION LEAF-CERTIFICATE PINNING EXISTS IN SOURCE; COMPONENT, CHAIN-VALIDATION AND ROTATION ALIGNMENT REMAIN OPEN.  
**Scope:** Documentation-only inspection. No Android runtime, dependency, Gradle, CI or build changes.

## 1. Existing implementation evidence

### Pin parser and trust manager

`apps/android/app/src/main/java/com/glafira/mobile/bridge/BridgeTlsPinning.kt`:
- accepts a SHA-256 fingerprint in 64-hex form, optionally with `sha256:` prefix and colon separators;
- computes SHA-256 over the presented leaf certificate DER bytes;
- checks the leaf certificate validity dates;
- rejects an empty chain and a leaf whose fingerprint does not match;
- installs the trust manager through an `SSLContext` and `HttpsURLConnection.sslSocketFactory`;
- deliberately does not replace the default hostname verifier.

This is leaf-certificate fingerprint pinning. It is not SPKI/public-key pinning. The trust manager shown verifies the leaf fingerprint and validity, but does not perform ordinary intermediate/root certificate-chain validation itself.

### Pairing path

`BridgePairingClient.claim` calls `BridgeTlsPinning.configure(activeConnection, payload.certificateSha256)` before sending the pairing claim. The QR payload parser validates an HTTPS Bridge URL, explicit host/port, expiry, one-time tokens and the `sha256:` fingerprint format. The connection store persists the Bridge URL, certificate fingerprint and device ID as non-secret pairing metadata.

### Session path

`BridgeSessionClient.requestJson` also calls `BridgeTlsPinning.configure(active, bridge.certificateSha256)` for the saved Bridge connection. The saved pairing identity includes the Bridge URL, device ID and certificate fingerprint.

### Existing unit tests

`BridgeTlsPinningTest.kt` covers:
- canonical and colon-separated fingerprint parsing;
- malformed fingerprint rejection;
- TLS socket-factory creation;
- rejection of a leaf certificate with a mismatched fingerprint;
- acceptance of a leaf certificate with its exact SHA-256 fingerprint.

The tests use a synthetic certificate. This evidence does not establish a full TLS handshake, hostname-verification integration, intermediate-chain behavior, rotation overlap or backup-pin recovery.

## 2. Difference from the current owner-selected draft

The GLF-BLK-020 draft states that the owner-selected Android pinning component is OkHttp `CertificatePinner`, with ordinary platform TLS, certificate-chain validation and hostname verification retained.

The inspected current implementation instead uses `HttpsURLConnection` plus a custom `X509TrustManager` that pins the leaf certificate fingerprint. No call to OkHttp `CertificatePinner` is present in the inspected pairing/session clients.

**Finding:** pinning is wired into both pairing and session requests, but the implementation does not match the component described as owner-selected in the current draft. This is a concrete implementation/design discrepancy, not proof that the draft selection has been implemented.

## 3. Open TLS decisions and proof gates

| Item | Current evidence | Remaining work |
|---|---|---|
| Pin representation | Leaf certificate SHA-256 | Owner-approved choice between certificate and SPKI must be explicit and consistent with QR format |
| Pinning component | Custom `HttpsURLConnection` trust manager | Reconcile with draft's OkHttp `CertificatePinner` selection; no dependency or migration made here |
| Chain validation | Leaf validity and exact leaf hash checked | Demonstrate required intermediate/chain validation without weakening pinning |
| Hostname verification | Default verifier intentionally left untouched | Add integration evidence that host mismatch fails during a real TLS handshake |
| Rotation | One saved certificate fingerprint | Current + backup pin overlap, expiry, owner-controlled recovery and key-loss handling remain unproven |
| TLS minimum | Server config validates TLS 1.2 minimum | Verify client/server protocol floor and downgrade rejection across supported platforms |
| Failure behavior | Fingerprint mismatch raises certificate failure | Verify pairing/session fail closed, do not clear pin, and do not silently re-pair |
| Tests | Parser and synthetic trust-manager unit tests | Handshake-level tests for host mismatch, expired cert, wrong pin, backup rotation and failure recovery |

The draft's stated backup-pin and intermediate-validation requirements are not demonstrated by the inspected unit tests. The final choice of certificate vs SPKI is explicitly unresolved in the draft and is not made here.

## 4. Disposition

OQ-041-012 is **PARTIALLY_IMPLEMENTED / INTEGRATION_AND_POLICY_ALIGNMENT_OPEN**:
- Pairing and session call sites do apply the saved leaf-certificate pin.
- Existing unit tests cover parser and trust-manager decisions.
- The current implementation does not match the draft's OkHttp component statement.
- Chain validation, handshake hostname evidence, backup pin/rotation, expiry and recovery remain open.

A successor implementation task must follow an explicit owner reconciliation of the component and pin representation. This assessment does not change Android source or dependencies and does not touch the separate Ed25519 compatibility anomaly.

## 5. Non-claims

- No Android or Windows build was run or changed.
- No dependency, certificate/SPKI representation, TLS floor, rotation policy or provider was selected.
- No production persistence, authority, fencing or database decision was made.
- The pinned identity-transition contract, branch protection, required-ci, P0/P1/P2, CANDIDATE, GAP_CODE, RRS and Voice remain untouched.
- PR #899 remains Draft; 047 remains paused until 041 is complete.
