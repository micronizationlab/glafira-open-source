# GLAFIRA 041 — Android OkHttp source and dependency readiness

**Date:** 2026-12-17
**Scope:** Static repository inspection only. No Android source, dependency, lockfile, workflow or build changes.

## 1. Owner-selected target

The accepted Owner direction is OkHttp `CertificatePinner` with SPKI SHA-256 current and backup pins, ordinary platform certificate-chain validation and hostname verification. No custom TrustManager may replace or weaken those checks.

## 2. Current source call sites

The current Android source still uses `HttpsURLConnection` and the custom `BridgeTlsPinning` trust manager:

- `apps/android/app/src/main/java/com/glafira/mobile/bridge/BridgeTlsPinning.kt` computes SHA-256 over the leaf certificate DER bytes, checks leaf validity and installs a custom `X509TrustManager` through `SSLContext`.
- `BridgePairingClient` calls `BridgeTlsPinning.configure` before sending the pairing claim.
- `BridgeSessionClient.requestJson` calls the same configure method for saved Bridge sessions.
- The pairing QR and saved connection currently carry one `certificateSha256` leaf fingerprint, not a current/backup SPKI pin set.

The current trust manager does not perform ordinary PKIX chain validation itself. Leaving the default hostname verifier unchanged does not compensate for the missing chain validation.

## 3. Dependency declaration evidence

Inspected current `main`:

| File | Finding |
|---|---|
| `apps/android/app/build.gradle` | No direct OkHttp dependency declaration |
| `apps/android/gradle/libs.versions.toml` | No OkHttp/Okio version or library alias |
| `apps/android/app/gradle.lockfile` | No `com.squareup.okhttp3:okhttp` or Okio artifact entry |
| `apps/android/gradle/verification-metadata.xml` | Not changed or regenerated; must be reconciled if a dependency is later approved |

This establishes absence from the inspected direct dependency/configuration/lock records. It does not claim that no unrelated repository component could ever resolve OkHttp transitively; no such dependency is currently declared by the Android app in the inspected files.

## 4. Exact migration prerequisites

Before an isolated Android implementation task can safely proceed:

1. Supply authenticated current and backup SPKI SHA-256 pins, each with provenance and independent verification.
2. Supply the canonical production Bridge hostname(s) to which the pins apply.
3. Define Owner-controlled overlap and retirement behavior for current/backup pins.
4. Reconcile the existing QR/saved-connection `certificateSha256` representation with the accepted SPKI representation; do not reinterpret an existing leaf fingerprint as SPKI.
5. Approve the exact OkHttp version and dependency update path, including version catalog, lockfile and dependency-verification metadata.
6. Specify handshake-level tests for valid chain/hostname + current pin, backup pin, wrong pin, untrusted/expired chain, hostname mismatch, and no silent re-pair.
7. Authorize a permitted source-validation workflow that does not run prohibited Android/Windows builds.

## 5. Non-decisions

- No OkHttp version is selected.
- No dependency or lockfile is modified.
- No SPKI hash, production hostname or pin overlap duration is invented.
- No custom TrustManager or hostname-verification bypass is added.
- No Android/Windows build, Gradle workflow or protected path is touched.
- The separate Android Ed25519 anomaly remains untouched.
- PR #899 remains Draft; 047 and 042 remain paused.


## 6. Additional repository evidence — 2026-12-17

**Inspected main:** `c843e03f292f15d522c9bebfc1c360e9c897f608`.

- The Android app's checked-in dependency verification metadata at `apps/android/gradle/verification-metadata.xml` was not changed or regenerated during this inventory. Any later approved OkHttp dependency addition must reconcile its checksums/signatures there as well as in the version catalog and lockfile.
- The pairing QR schema and saved Bridge connection currently carry one `certificate_sha256` leaf-certificate fingerprint. They do not encode SPKI pins, a current/backup pair, pin-set version or overlap validity.
- Existing tests exercise parsing and a synthetic trust-manager decision. They do not establish a full TLS handshake or platform chain/hostname behavior.

The dependency inventory is static only. No Gradle resolution, dependency addition, Android build or workflow execution was performed. An implementation task must explicitly authorize the exact dependency/version and permitted source-validation path.
