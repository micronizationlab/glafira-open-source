# SQLite3MC Android encryption POC

Isolated, non-production proof of concept for SQLite3 Multiple Ciphers 2.8.0 Android Bindings.

- Upstream: https://github.com/utelle/SQLite3MultipleCiphers
- Release: https://github.com/utelle/SQLite3MultipleCiphers/releases/tag/v2.8.0
- AAR: sqlite3mc-2.8.0-sqlite-3.54.1-android.aar
- SHA-256: 744e4eccdb87a62a4b5b21fe5eed3039eee93aeb0996b325d0a027aa12885733
- License: MIT

The dedicated workflow verifies the Sigstore signature on upstream SHA256SUMS, checks the AAR digest, verifies its GitHub artifact attestation, and inspects the actual manifest package/minSdk, required Java classes, native library name, all four ABIs and ELF LOAD alignment. After packaging, it also runs Android's zipalign 16 KB check against the produced APK. The verified AAR manifest declares minSdk 21; the isolated app uses minSdk 26. The 64-bit arm64-v8a and x86_64 libraries are 16 KB aligned. The 32-bit armeabi-v7a and x86 libraries use 4 KB alignment; Android's 16 KB page-size compatibility checks apply to 64-bit targets, so these are retained only for legacy 4 KB devices.

The bindings use org.sqlite.database.sqlite; sqliteX must be loaded before any SQLite object is used. The helper applies PRAGMA key before any other SQL and reads sqlite_master immediately because the key pragma itself does not prove that the key is correct.

Strict boundaries: no production Android source, Gradle manifest, lockfile, database, migration, backup policy or key material is changed. Each instrumentation test generates a fresh random 32-byte key in memory; the key is never persisted. This is test-only and not a production key-management design. Production adoption still requires Android Keystore wrapping of a random database key, key lifecycle/re-enrollment design, crash-safe migration and backup/restore validation. Room compatibility and device performance are not assumed.

Run from repository root after the workflow places the verified AAR in app/libs:

    ./poc/android-sqlite3mc/gradlew -p poc/android-sqlite3mc --no-daemon :app:assembleDebug :app:assembleDebugAndroidTest
    ./apps/android/gradlew -p poc/android-sqlite3mc --no-daemon connectedDebugAndroidTest
