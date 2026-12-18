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
