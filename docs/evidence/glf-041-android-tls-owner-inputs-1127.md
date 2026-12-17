# GLAFIRA 041 — Android Bridge TLS Owner input gate 1127

**Issue:** #1127  
**Current status:** OWNER INPUT REQUIRED — IMPLEMENTATION BLOCKED  
**Selected component:** OkHttp CertificatePinner (GLF-CAN-097), already selected by Owner  
**Build status:** NO ANDROID BUILD AUTHORIZED BY THIS DOCUMENT

## 1. Existing source and design discrepancy

The current Android source uses `HttpsURLConnection` plus a custom `X509TrustManager` and compares a SHA-256 digest of the leaf certificate DER bytes. Pairing and session call sites apply that leaf-certificate fingerprint.

The Owner-selected design is OkHttp `CertificatePinner`, with ordinary platform TLS, normal certificate-chain validation and hostname verification retained. OkHttp CertificatePinner pins the certificate public key (SPKI) using SHA-256 Base64 pins in the `sha256/<base64>` form. This is not the same representation as the current leaf-certificate DER fingerprint.

No provider reselection is requested. The remaining pin representation must be explicitly confirmed and aligned with the selected OkHttp component.

## 2. Exact Owner inputs required

| Input | Required value/evidence | Current state |
|---|---|---|
| Canonical production Bridge hostname | Exact DNS FQDN used by authenticated production clients; no IP, guessed hostname, LAN discovery name or wildcard substitution | NOT PROVIDED |
| Current SPKI pin | Exact `sha256/<base64>` value for the current server public key, tied to the canonical hostname and key/certificate lifecycle | NOT PROVIDED |
| Backup SPKI pin | Separately provisioned `sha256/<base64>` value for the backup key, with proof that the corresponding private key is controlled and available for rotation | NOT PROVIDED |
| Pin representation | Explicit confirmation that the production pin format is SHA-256 SPKI compatible with OkHttp CertificatePinner, rather than the current certificate-DER hash | OWNER CONFIRMATION REQUIRED |
| Rotation overlap | Bounded duration during which current and backup pins may both be accepted; start/end conditions and expiry behavior | NOT PROVIDED |
| Recovery/revocation | Owner-authorized procedure for legitimate key rotation and lost/compromised old private key; old identity must be revoked and no silent trust reset allowed | NOT PROVIDED |
| Configuration source | Exact approved source for hostname and pins, including how values are promoted between environments without exposing private keys | NOT PROVIDED |
| No-build validation path | Explicitly permitted source-only validator and acceptance evidence; no Android/Windows build until this path and inputs are accepted | NOT APPROVED |

## 3. Required behavior after inputs are supplied

- Configure OkHttp CertificatePinner for the exact canonical hostname and accepted current+backup SPKI pins.
- Keep normal platform chain validation and hostname verification enabled.
- Reject unknown, missing, malformed, expired or wrong-host pins; never silently clear or replace a saved pin.
- Planned rotation accepts the explicitly provisioned current/backup overlap only for the approved bounded period.
- Loss or compromise of the old private key invokes the accepted Owner recovery/revocation procedure; it does not silently accept a new key.
- Do not log private keys, bearer tokens, recovery material or other secrets. Public pin values are not private keys, but their provenance and integrity still require control.

## 4. Explicit non-decisions and boundaries

- No hostname, SPKI pin, backup pin, overlap duration or recovery exception is invented here.
- No Android dependency, source, Gradle lockfile, CI workflow or runtime code is changed.
- No Android build is run.
- No custom TLS provider is selected; OkHttp CertificatePinner remains the selected pinning component.
- No change to the separate Android Ed25519 compatibility anomaly.
- No production authority, persistence, database, fencing or multi-instance decision.
- 047 and 042 remain paused.

## 5. Effect on GLAFIRA 041

OQ-041-012 remains OPEN until the Owner supplies/accepts the exact hostname, pin representation and current/backup pins, overlap/recovery behavior, and permitted no-build validation path. Android TLS implementation and production handshake tests remain blocked. GLAFIRA 041 remains INCOMPLETE.
