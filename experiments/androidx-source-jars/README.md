# AndroidX source-JAR catalog

This catalog acquires 15 exact Google Maven source JARs and POM files for eight AndroidX families: Biometric, CameraX, Room, WorkManager, DataStore, Health Connect, Core KTX and Lifecycle.

Versions are pinned from the official AndroidX stable release index as of 2026-12-18. The catalog uses artifact-level source JARs rather than downloading the full AndroidX monorepo.

## Acquisition and validation

A trusted push to main after merge or manual workflow dispatch requires the owner-approved GLAFIRA_APPROVED_HTTPS_PROXY secret. Pull-request CI runs local tests only. The acquisition script constructs URLs from validated Maven coordinates, records SHA-256/size for source JAR and POM, checks ZIP CRC and bounded metadata, and parses POM license declarations.

Only the inventory is published. Source JAR bytes remain ephemeral pending exact license and intended redistribution review. No Gradle dependency, lockfile, annotation processor, Android permission, runtime capability or user data is changed.

The owner-approved proxy secret must be an http:// CONNECT proxy URL without embedded credentials; unsupported https:// proxy URLs fail closed in the standard-library transport.
\n\nAfter a catalog PR merges into main, the workflow acquires sources from trusted main via a guarded pull_request_target closed event. PR-head code is never executed with the approved proxy secret.\n
