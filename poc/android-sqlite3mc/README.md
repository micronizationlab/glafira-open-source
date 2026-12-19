# SQLite3MC Android encryption POC

Isolated, non-production proof of concept for SQLite3 Multiple Ciphers 2.8.0 Android Bindings.

- Upstream: https://github.com/utelle/SQLite3MultipleCiphers
- Release: https://github.com/utelle/SQLite3MultipleCiphers/releases/tag/v2.8.0
- AAR: sqlite3mc-2.8.0-sqlite-3.54.1-android.aar
- SHA-256: 744e4eccdb87a62a4b5b21fe5eed3039eee93aeb0996b325d0a027aa12885733
- License: MIT
- Build toolchain: Android Gradle Plugin 9.3.1 and Gradle wrapper 9.5.1 (SHA-256 pinned in the wrapper properties).

The scoped Fast CI job downloads the immutable release assets, verifies the Sigstore signature on SHA256SUMS, checks the AAR digest and GitHub artifact attestation, and inspects the actual AAR manifest, classes, native library, ABI directories and ELF LOAD alignment. It then builds the isolated app, verifies APK zip alignment and runs the Android instrumentation suite on an API 35 emulator. Results are reported by CI; no compatibility or 16 KB support claim is made before that run passes.

The bindings use org.sqlite.database.sqlite; System.loadLibrary("sqliteX") must run before any SQLite object is used. The helper supplies the raw hexadecimal key in the SQLite URI at open time (file:...?...hexkey=...). This is required for WAL: upstream Android Bindings documentation warns that PRAGMA key is incompatible with Android WAL connection pooling because it configures only one physical connection. The POC therefore verifies WAL using URI-based key setup and does not issue PRAGMA key.

Strict boundaries: the SQLite3MC POC does not change production Android application source, database, migration, backup policy, signing identity, key material or runtime storage. A separate owner-approved scope extension in the same existing PR updates only the production Android build-tool/plugin declarations and the generated dependency-security metadata; it does not adopt SQLite3MC in production. Each instrumentation test generates a fresh random 32-byte key in memory; the key is never persisted. Production adoption still requires Android Keystore wrapping of a random database key, key lifecycle/re-enrollment design, crash-safe migration, backup/restore validation and reference-device measurements. Room compatibility remains unknown.

Run after placing the verified AAR in app/libs:

    bash poc/android-sqlite3mc/gradlew -p poc/android-sqlite3mc --no-daemon :app:assembleDebug :app:assembleDebugAndroidTest
    bash poc/android-sqlite3mc/gradlew -p poc/android-sqlite3mc --no-daemon connectedDebugAndroidTest

Schema initialization is based on the authenticated database's actual `sqlite_master` state, not whether the file exists. A shared per-path process lock serializes first-open work across helper instances, while `CREATE TABLE IF NOT EXISTS` makes retries safe after interrupted file creation; dedicated instrumentation covers both cases.
