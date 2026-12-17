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
