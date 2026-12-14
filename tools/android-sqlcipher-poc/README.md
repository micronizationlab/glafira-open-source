# GLAFIRA SQLCipher compatibility POC

This is an isolated build-and-runtime probe for the SQLCipher Android Community 4.21.0 candidate identified in ADR-0027.

It is deliberately **not** part of the production Android application. It does not modify production dependencies, databases, backup policy, Keystore ownership, or migration behavior.

## Pinned test matrix

- SQLCipher Android Community: 4.21.0
- AndroidX SQLite: 2.7.0
- Android Gradle Plugin: 8.9.1
- Gradle: 8.11.1 (official distribution SHA-256 pinned in CI)
- Kotlin Gradle plugin: 2.2.10
- compileSdk: 36; minSdk: 26; targetSdk: 35
- Emulator: API 36, Google APIs, x86_64

The instrumentation test creates a disposable database in the app cache directory, writes and reads one row with the same ephemeral 256-bit test key, checks that the database header is not plaintext SQLite, and verifies that a different key cannot read the database. CI also checks that the APK packages the four upstream-supported native ABIs.

The test key is generated randomly for one test invocation. It is not a production key-management example. Production key wrapping and migration remain governed by ADR-0027 and are not implemented here.

## Community edition attribution

This POC uses SQLCipher for Android Community Edition, distributed by Zetetic under its BSD-style Community license. See the [upstream SQLCipher for Android project](https://github.com/sqlcipher/sqlcipher-android) and the license/attribution terms published there. This notice is retained with the POC so the attribution obligation is visible to maintainers and users of the test harness.

No claim is made here about Realme 8i performance. Physical-device benchmarking remains a separate acceptance gate.
