# SQLite3MC Android encryption POC

Isolated, non-production proof of concept for SQLite3 Multiple Ciphers 2.8.0 Android Bindings.

- Upstream: https://github.com/utelle/SQLite3MultipleCiphers
- Release: https://github.com/utelle/SQLite3MultipleCiphers/releases/tag/v2.8.0
- AAR: sqlite3mc-2.8.0-sqlite-3.54.1-android.aar
- SHA-256: 744e4eccdb87a62a4b5b21fe5eed3039eee93aeb0996b325d0a027aa12885733
- License: MIT

The dedicated workflow verifies the Sigstore signature on upstream SHA256SUMS, checks the AAR digest, verifies its GitHub artifact attestation, and inspects classes, native library names, four Android ABIs and 16 KB ELF LOAD alignment before compiling.

The bindings use org.sqlite.database.sqlite; sqliteX must be loaded before any SQLite object is used. The helper applies PRAGMA key before any other SQL and reads sqlite_master immediately because the key pragma itself does not prove that the key is correct.

Strict boundaries: no production Android source, Gradle manifest, lockfile, database, migration, backup policy or key material is changed. The fixed key is test-only. Production adoption still requires Android Keystore wrapping of a random database key, key lifecycle/re-enrollment design, crash-safe migration and backup/restore validation. Room compatibility and device performance are not assumed.

Run from repository root after the workflow places the verified AAR in app/libs:

    ./poc/android-sqlite3mc/gradlew -p poc/android-sqlite3mc --no-daemon :app:assembleDebug :app:assembleDebugAndroidTest
    ./apps/android/gradlew -p poc/android-sqlite3mc --no-daemon connectedDebugAndroidTest
