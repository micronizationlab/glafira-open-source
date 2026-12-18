# AndroidX source-JAR acquisition

**Date:** 2026-12-18
**Issue:** #1133
**Pinned artifacts:** 15 source JARs plus 15 POM files.

## Selected families and stable versions

- Biometric 1.4.0
- CameraX 1.7.0
- Room 2.8.5
- WorkManager 2.12.0
- DataStore 1.3.0
- Health Connect 1.1.0
- Core KTX 1.20.0
- Lifecycle 2.11.1

Versions are pinned from the AndroidX stable release channel/version index as of 2026-12-18. These are acquisition pins, not GLAFIRA dependency decisions.

## Why artifact-level source JARs

The cross-stage portfolio catalog includes the AndroidX monorepo, but a monorepo archive is too broad and may exceed the per-archive acquisition cap. Google Maven source JARs provide exact module-level artifacts and matching POM metadata. This is the more bounded path for comparing Room, WorkManager, DataStore, Biometric and future device/media APIs.

## Evidence and boundaries

- Record exact coordinates, SHA-256 and size for each source JAR and POM.
- Validate ZIP CRC and bounded entry/uncompressed-size limits.
- Parse POM license declarations and source-JAR license/NOTICE paths as unreviewed evidence only.
- Manual acquisition requires the owner-approved HTTPS proxy; pull-request CI runs local tests only.
- Publish inventory only; source JAR bytes remain ephemeral pending license review.
- No Gradle dependency, permission, annotation processor, runtime behavior or personal data access is introduced.

- Proxy transport accepts only an owner-approved http:// CONNECT endpoint without embedded credentials; TLS-to-proxy URLs fail closed because urllib does not support that transport, and NO_PROXY bypasses are cleared.

## Current GLAFIRA Android compatibility screen (verified 2026-12-18)

The current app baseline is AGP 8.7.3, Kotlin 2.0.21, compile/target SDK 35, minSdk 26 and Java 17. The app currently integrates Compose, Navigation Compose, Activity Compose, Lifecycle Runtime Compose 2.8.7 and ZXing 4.3.0. Its background outbox scheduler is the Android platform `JobScheduler` / `JobService`, not WorkManager.

The 15 source-JAR/POM coordinates are discovery and compatibility-review candidates only. They are not current dependencies:
- Biometric 1.4.0: no BiometricPrompt integration is present; do not add until a concrete device-auth flow and Keystore binding are specified.
- CameraX 1.7.0: the existing pairing scanner uses ZXing and the CAMERA permission; CameraX is an alternative camera stack, not an automatic addition.
- Room 2.8.5: no Room database or Room DAO is present; current local persistence choices must be mapped before any database framework is introduced.
- WorkManager 2.12.0: the current outbox uses JobScheduler; compare semantics and OEM/Doze behavior before replacement or coexistence.
- DataStore 1.3.0: no DataStore usage is present; existing preferences and encrypted/private data boundaries must be inventoried first.
- Health Connect 1.1.0: no health-data feature or permission contract is authorized.
- Core KTX 1.20.0 and Lifecycle 2.11.1: these overlap the current AndroidX platform foundation; upgrading from the current pinned versions requires Kotlin/AGP metadata and API compatibility verification, not a blind version bump.

The catalog contains 15 pinned source-JAR/POM coordinates. However, no source-acquisition run or downloadable source artifact is yet recorded for this PR. The workflow now supports a trusted push to main after merge as well as manual dispatch. The owner-approved proxy secret is required by the workflow; until that run completes, source bytes, archive hashes, exact source license/NOTICE texts and nested dependency evidence are NOT_VERIFIED. PR Gate validates the local acquisition code only and is not proof that the 15 source JARs were downloaded.

No candidate is added to Gradle manifests or permissions by this evidence update.


## Metadata-only output for nested review

The trusted acquisition workflow now publishes inventory, exact POM files and extracted LICENSE/NOTICE files from each source JAR. Full source JARs remain ephemeral. Each source record includes the total license-file candidate count, extracted file paths and SHA-256 digests, a 200-file cap and explicit truncation flag. POM dependency/license declarations can be reviewed without retaining or publishing full source code. The post-merge artifact must show all 15 coordinates downloaded and no unresolved truncation before the source review is complete.


## Trusted post-merge trigger

The workflow acquires only after a merged same-repository PR targets main, via `pull_request_target: closed`. The job explicitly checks out `refs/heads/main` and verifies merged status, base branch and same-repository head. Ordinary pull_request events run tests only; no PR-head code is executed with the approved proxy secret.
