# GLAFIRA 041 — TLS pin material readiness

**Status:** Owner direction accepted; integrated Android source change blocked by missing pin material and source/build constraints.

## Accepted direction

- Use OkHttp CertificatePinner.
- Pin SPKI SHA-256 values, not leaf-certificate fingerprints.
- Supply both current and backup pins.
- Retain normal certificate-chain validation and hostname verification.
- Do not introduce a custom TrustManager.

## Evidence boundary

The current repository evidence does not provide authenticated current and backup SPKI pin values or a verified production service hostname to bind them to. A leaf certificate fingerprint from Bridge certificate metadata is not an SPKI pin and must not be substituted.

## Required material before implementation

1. Canonical production hostname(s) used by the Android client.
2. Current SPKI SHA-256 pin derived from the authenticated production public key/certificate chain.
3. Backup SPKI SHA-256 pin and proof that it belongs to the planned backup key.
4. Provenance and independent validation record for both pins.
5. Rotation overlap/retirement procedure so clients are not stranded during key change.
6. Explicitly permitted Android source-validation workflow. Android/Windows builds remain prohibited.

## Non-decisions

Do not invent hashes, copy a leaf fingerprint into the pin list, relax hostname verification, add a custom trust manager, modify workflows or run Android/Windows builds.

**Disposition:** source implementation blocked until the above material and permitted validation path exist.


## 6. Current-source reconciliation — 2026-12-17

**Inspected main:** `c843e03f292f15d522c9bebfc1c360e9c897f608`.

- The current Bridge pairing metadata exposes `certificate_sha256`, computed from the complete leaf certificate DER by the server certificate validator.
- Android QR parsing accepts that 64-hex value; the saved pairing store persists one value under `certificate_sha256`.
- Pairing and session clients both pass the saved value to the custom leaf-certificate fingerprint trust manager.
- This data path is not compatible with the Owner-selected OkHttp SPKI pin representation without an explicit data-contract migration.
- Current source does not contain an authenticated current/backup SPKI pin set or a canonical production DNS hostname. No value can safely be filled from the leaf fingerprint.

The source-validation workflow must be separately authorized and must not run prohibited Android/Windows builds. The Android Ed25519 anomaly remains out of scope.
