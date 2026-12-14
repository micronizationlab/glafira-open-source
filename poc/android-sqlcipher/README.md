# Isolated SQLCipher Android API 36 POC

**Non-production compatibility experiment.** This project is not included by `apps/android/settings.gradle`, is not packaged into GLAFIRA, and must never open or migrate either production Android database.

## Pinned toolchain

- Android Gradle Plugin 8.9.1
- Gradle 8.11.1, downloaded only from `https://services.gradle.org` and checked against the official SHA-256 in `gradle/wrapper/gradle-wrapper.properties`
- Java 17; compileSdk 36, targetSdk 35, minSdk 26
- `net.zetetic:sqlcipher-android:4.21.0`
- `androidx.sqlite:sqlite:2.7.0`
- Java-only POC: no Kotlin Gradle plugin is applied. The published SQLCipher metadata declares Kotlin stdlib 2.2.10; the resolved graph is captured in the isolated lock and verification metadata.

The Gradle bootstrap scripts are reused from the existing GLAFIRA Android build, including checksum validation and race-safe installation. No wrapper JAR is needed by this repository's bootstrap convention.

## Run

From this directory:

```powershell
.\gradlew.bat --version
.\gradlew.bat --no-daemon --dependency-verification=strict :app:assembleDebug :app:assembleDebugAndroidTest
.\gradlew.bat --no-daemon --dependency-verification=strict :app:connectedDebugAndroidTest
```

On Linux/macOS use `./gradlew` with the same arguments.

## Evidence and limits

The instrumented tests load `libsqlcipher` explicitly before database use; create, write, close and reopen an encrypted database; reject a wrong key; and verify that a tampered database fails closed without deleting/replacing the original. The CI workflow inspects the built APK's native library paths for all four upstream ABIs and records build duration, APK size and per-ABI native library sizes.

This POC uses a fixed test-only key. It does **not** implement Android Keystore key management, production migration, backup/recovery, or a live-database encryption design.

## License/provenance gate — not accepted for production

Zetetic's published Maven POM points to the vendor license URL and does not declare a normalized SPDX license identifier. The vendor describes the Community license as a custom BSD-style license. The upstream v4.21.0 source tag says `Copyright (c) 2008-2023, ZETETIC LLC`, while the current vendor Community Edition guidance requests `Copyright (c) 2008-2026, ZETETIC, LLC`. This POC records the discrepancy; it does not choose which notice governs redistribution, edit vendor text, or approve production bundling.

Sources:
- https://github.com/sqlcipher/sqlcipher-android/tree/v4.21.0
- https://github.com/sqlcipher/sqlcipher-android/blob/v4.21.0/LICENSE
- https://central.sonatype.com/artifact/net.zetetic/sqlcipher-android/4.21.0
- https://www.zetetic.net/sqlcipher/license/
- https://www.zetetic.net/sqlcipher/sqlcipher-for-android-migration/

A passing POC does not close the Realme 8i benchmark, owner recovery policy, vendor notice reconciliation, production dependency adoption, or production migration gates.
