# AndroidX source-JAR acquisition

**Date:** 2026-12-18
**Task:** `androidx-current-source-jars-1143`
**Selected artifacts:** 15 exact source JARs plus 15 matching POM files.

## Selection rule

The final acquisition set is derived from `apps/android/app/gradle.lockfile`, not from a list of future AndroidX features. Every selected Maven coordinate and version must be present in the current lockfile. This is source-only evidence for the native Kotlin/Compose Android client; no dependency or runtime change is made.

| Maven coordinate | Current use |
|---|---|
| `androidx.activity:activity-compose:1.10.1` | Compose Activity host |
| `androidx.activity:activity:1.10.1` | Activity Result API / scanner integration |
| `androidx.compose.ui:ui:1.7.7` | Compose UI |
| `androidx.compose.material3:material3:1.3.1` | Material 3 UI |
| `androidx.navigation:navigation-compose:2.8.8` | Compose navigation |
| `androidx.lifecycle:lifecycle-runtime-compose:2.8.7` | Lifecycle-aware Compose state |
| `androidx.compose.runtime:runtime:1.7.7` | Compose runtime |
| `androidx.compose.foundation:foundation:1.7.7` | Compose layout/interaction foundation |
| `androidx.compose.material:material-icons-core:1.7.7` | Compose icon vectors |
| `androidx.core:core:1.13.1` | AndroidX Core runtime |
| `androidx.core:core-ktx:1.13.1` | AndroidX Core Kotlin extensions |
| `androidx.lifecycle:lifecycle-runtime:2.8.7` | Lifecycle runtime |
| `androidx.lifecycle:lifecycle-viewmodel:2.8.7` | Lifecycle ViewModel |
| `androidx.navigation:navigation-runtime:2.8.8` | Navigation runtime |
| `androidx.navigation:navigation-common:2.8.8` | Navigation common runtime |

## Explicit exclusions

Biometric, CameraX, Room, WorkManager, DataStore and Health Connect are not current GLAFIRA Android dependencies and are not acquired. The outbox scheduler uses the Android platform `JobScheduler` / `JobService`, not WorkManager. The pairing scanner uses ZXing; CameraX is not added as a second camera stack. No Health Connect permission or personal health-data access is introduced.

## Acquisition and integrity

- Construct Google Maven source-JAR and POM URLs only from validated group/artifact/version coordinates.
- Require the owner-approved HTTP CONNECT proxy; reject TLS-proxy URLs unsupported by the current urllib transport and clear `NO_PROXY` bypasses.
- Manual acquisition is permitted only on `refs/heads/main`; PRs run local tests only. A trusted merged same-repository PR targeting main checks out `refs/heads/main` before acquisition.
- Verify ZIP CRC before extraction, plus entry-count and uncompressed-size caps.
- Reject duplicate ZIP names, case/Unicode-normalized path collisions, traversal, Windows drive/ADS paths, reserved Windows names and unsafe trailing dot/space paths before extracting metadata.
- Use collision-free output slugs derived from the complete Maven coordinate; fail before concurrent downloads if slugs collide.
- Count oversized LICENSE/NOTICE files as candidates and set `license_truncated=true` whenever any candidate is omitted by size or count cap.
- Publish inventory, exact POMs and bounded extracted LICENSE/NOTICE metadata only. Full source JAR bytes remain ephemeral.
- A valid source JAR with no embedded license file is allowed; the workflow verifies extracted-file counts against inventory rather than requiring a nonempty metadata directory.

POM declarations and source license files are unreviewed evidence, not approval. Exact direct/transitive license and NOTICE review remains required before any redistribution or additional source reuse.

## Acquisition status

The catalog now contains exactly the 15 coordinates above. The previous candidate list for Biometric, CameraX, Room, WorkManager, DataStore and Health Connect has been removed from the acquisition manifest. Until a trusted post-merge run succeeds, the 15 source JARs and POMs are **selected but not yet acquired**. PR Gate validates the local script and workflow only; it does not prove a download occurred.

No Gradle dependency, lockfile, permission, annotation processor, runtime behavior, Mother Core authority, Bridge or personal data access is changed.
