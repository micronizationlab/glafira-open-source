# GLAFIRA 041 — Android Bridge TLS pinning implementation plan

**Status:** source patch staged separately; merge/validation blocked by the explicit no-Android-build boundary.
**Owner requirement:** OkHttp CertificatePinner, SPKI SHA-256, current + backup pins, normal certificate-chain validation and hostname verification.

## 1. Required implementation

Use OkHttp's `CertificatePinner` as an additive peer-certificate pin check. Do not install a custom `X509TrustManager`, custom `SSLSocketFactory`, or custom hostname verifier.

- Pin type: SPKI SHA-256 in OkHttp's `sha256/<Base64>` form.
- Require two distinct valid pins for the Bridge hostname: current and backup.
- Configure both pins on the same hostname using `CertificatePinner.Builder.add(host, current, backup)`.
- Build the Bridge client with the configured `CertificatePinner`.
- Leave OkHttp's platform trust manager and default hostname verification unchanged. This preserves normal chain validation and hostname checks before/alongside pin validation.
- Missing, malformed, duplicate or wrong-host pins fail closed. No fallback to unpinned transport.

## 2. Pin provisioning

The authenticated Owner-confirmed pairing/configuration path must provide the actual current and backup SPKI pins. This task must not invent, hardcode, derive from leaf-certificate fingerprints, or accept pins from unauthenticated server responses.

Pin rotation procedure and the authority for changing the active/backup pair remain tied to the existing Owner-approved configuration contract. This plan does not authorize a remote pin update protocol.

## 3. Validation

Required source-level tests:
- valid current + backup pin pair is accepted;
- missing, malformed, duplicate and wrong-format pins are rejected;
- a different hostname does not inherit the configured pins;
- a valid certificate chain with wrong SPKI pin is rejected;
- a matching SPKI pin with invalid chain or hostname remains rejected by the platform TLS checks.

## 4. Build boundary

The repository's current `scripts/classify_ci_scope.py` unconditionally selects Android APK build for any change beneath `apps/android/**`. The Owner's current instruction explicitly forbids Android builds. Therefore the Android source patch must remain unmerged until there is an owner-approved no-build validation path or the Android-build prohibition is lifted.

A source implementation has been staged on branch `android/041-okhttp-spki-pinning-001` and its initial PR #929 was closed to prevent further workflow runs. It is not merged and must not be treated as production-ready.

## 5. Non-claims

No Android/Windows build has been authorized by this plan. No pin values are selected. No custom trust manager or hostname verifier is permitted. No change to the Android Ed25519 anomaly, CI workflow, classifier, branch protection or required-ci is proposed.
