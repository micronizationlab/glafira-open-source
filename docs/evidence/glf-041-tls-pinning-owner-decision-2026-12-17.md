# GLAFIRA 041 — Android Bridge TLS pinning owner decision packet

**Decision date:** 2026-12-17  
**Owner decision:** ACCEPTED — OkHttp CertificatePinner; SPKI SHA-256 pins; current plus backup pin; normal certificate-chain validation and hostname verification retained.  
**Scope:** Owner-selected TLS direction and implementation proof plan. No Android code, dependency or build change is authorized here.

## 1. Accepted TLS policy

1. Use OkHttp `CertificatePinner` for Bridge HTTPS requests.
2. Pin representation is SHA-256 over SubjectPublicKeyInfo (SPKI), encoded in the format expected by OkHttp pin configuration (for example `sha256/<base64>`).
3. Maintain a current pin and a separately provisioned backup/next pin.
4. Retain ordinary platform TLS certificate-chain validation.
5. Retain hostname verification. Pinning is an additional constraint, not a replacement trust manager.
6. A chain/hostname failure or pin mismatch fails closed. Do not disable hostname verification, accept an unpinned certificate, clear the saved pin automatically or silently re-pair.

The backup pin must correspond to a separately controlled future key, not merely duplicate the current pin. The Owner has not selected a fixed overlap duration or automatic pin-distribution mechanism; those details must be included in the implementation plan and reviewed before coding.

## 2. Existing implementation discrepancy

The inspected Android code currently uses `HttpsURLConnection` and a custom `X509TrustManager` that hashes the leaf certificate DER. That is certificate pinning, not SPKI pinning, and does not match the selected OkHttp component. Its current tests do not establish full chain validation, hostname handshake behavior or backup-pin rotation.

The successor implementation must replace this path with OkHttp `CertificatePinner` consistently for pairing and session requests. Do not retain a parallel custom trust manager that weakens or bypasses platform chain validation.

## 3. Required implementation proof

- Valid chain + correct hostname + current SPKI pin succeeds.
- Valid chain + correct hostname + backup SPKI pin succeeds during the approved overlap.
- Wrong SPKI pin fails.
- Expired/untrusted chain fails even if a pin value happens to match.
- Hostname mismatch fails even if the SPKI pin matches.
- A pin mismatch does not clear the saved Bridge identity or silently re-pair.
- Pairing and session clients use the same approved pinning policy.
- Rotation from current to backup/new pin is tested before the old pin is removed.
- No custom trust manager disables or bypasses normal chain/hostname checks.

## 4. Implementation plan — not authorization to implement

1. Inventory OkHttp version and existing approved dependency graph without changing it.
2. Map pairing/session request construction and QR pin parsing.
3. Specify SPKI pin serialization and secure current/backup pin provisioning.
4. Define Owner-controlled overlap start/end and emergency recovery procedure.
5. Replace custom certificate-DER pinning with OkHttp CertificatePinner in one isolated Android implementation task.
6. Add handshake-level tests for chain, hostname, current pin, backup pin, expiry and failure behavior.

**Gate:** no Android source, dependency or build changes until the implementation task is independently preflighted. The separate Android Ed25519 anomaly remains out of scope.

## 5. Supersession and non-claims

This packet supersedes the prior open component/representation decision in OQ-041-012. It does not claim that TLS pinning is implemented or that Android integration is complete. No pin overlap duration, certificate lifecycle automation or secret/config delivery mechanism is selected here.
