# GLAFIRA 041 — Android Bridge TLS pinning preparation plan

**Status:** PLAN ONLY — implementation blocked pending Owner-provided hostname and SPKI pins.
**Selected component:** OkHttp CertificatePinner, per Owner decision already recorded in the controlling reconciliation.
**No runtime, dependency, lockfile or Android build changes are authorized by this plan.**

## 1. Inputs required from Owner

The following values must be supplied and authenticated by the Owner before implementation begins:

1. Canonical production Bridge DNS hostname (exact ASCII/IDNA hostname; no scheme, path, port or wildcard).
2. Current SPKI SHA-256 pin in OkHttp format: sha256/<base64>.
3. Backup SPKI SHA-256 pin in the same format, with confirmation that the corresponding private key is controlled, available and can be deployed.
4. Approved overlap interval and its start/expiry conditions.
5. Provenance for hostname and both pins (authoritative certificate/public-key source and confirmation channel).

No hostname, pin, certificate or key provenance may be inferred from repository URLs, test fixtures, public endpoints or existing leaf-certificate hashes.

## 2. Planned implementation sequence after inputs arrive

1. Verify both pins decode to exactly 32 bytes and are represented as canonical Base64 SHA-256 SPKI pins.
2. Independently calculate SPKI hashes from the authenticated current and backup public keys/certificate chain; compare byte-for-byte with the supplied pins.
3. Confirm the canonical hostname exactly matches the production Bridge endpoint and does not include a wildcard or URL component.
4. Migrate the Bridge client from the current HttpsURLConnection / custom leaf-certificate-DER pinning path to the already-selected OkHttp CertificatePinner component.
5. Preserve normal platform trust-chain validation and hostname verification; pinning is additive and must not replace either.
6. Add the current and backup SPKI pins for the exact hostname. Define a bounded overlap window and a tested rotation sequence before removing the old pin.
7. Ensure pin mismatch, invalid chain, hostname mismatch, absent pin configuration and expired overlap fail closed with no fallback to unpinned transport.
8. Add source-only validation and focused JVM tests. No Android APK or instrumentation build is part of the initial validation unless separately authorized.

## 3. Acceptance evidence

- Exact hostname and both SPKI pins have authenticated Owner provenance.
- Tests reject malformed pins, wrong hostname, invalid chain, current-pin mismatch, backup-pin-only behavior outside the approved overlap, and unpinned fallback.
- Positive tests prove current pin and approved backup pin work only for the exact hostname and approved overlap.
- Platform hostname verification and certificate-chain validation remain enabled.
- Dependency/license/lockfile review is complete for the selected OkHttp version before changing manifests.
- No production handshake claim is made from unit tests alone.

## 4. Hard stop

Until the Owner supplies the exact hostname and current/backup SPKI pins, do not:
- edit Android source, Gradle manifests or lockfiles;
- generate, guess, scrape or substitute pins;
- change certificate or trust-manager behavior;
- run Android builds or instrumentation tests.

This plan does not touch the protected Android Ed25519 anomaly, Android/Windows build workflows, branch protection, required-ci, RRS, Voice, or production authority/persistence decisions.
