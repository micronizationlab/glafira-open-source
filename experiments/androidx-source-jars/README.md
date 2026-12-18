# AndroidX source JAR selection

This is a bounded source-evidence set for the **current native Kotlin/Compose Android dependency graph**, not a catalogue of future Android features.

The manifest contains exactly 15 AndroidX Maven coordinates whose exact versions appear in `apps/android/app/gradle.lockfile`: Activity, Compose UI/Material 3/Foundation/Runtime, Navigation, Lifecycle and Core. The source JAR and POM for each coordinate are downloaded through the owner-approved proxy, SHA-256 recorded, and ZIP integrity checked.

Explicitly excluded because they are not current GLAFIRA Android dependencies: WorkManager, Room, CameraX, Biometric, DataStore and Health Connect. Android background execution currently uses the accepted native JobScheduler path; no second scheduler or health-data permission is introduced.

Full source JARs remain only on the ephemeral runner. The published artifact contains inventory, POMs and bounded LICENSE/NOTICE metadata. POM declarations and source license files are evidence, not license approval. A missing license file in a valid source JAR is allowed and recorded; any oversized or truncated license metadata keeps `license_truncated=true`.

ZIP processing rejects duplicate entry names, normalized path collisions, traversal, Windows drive/ADS paths and reserved Windows names before extracting metadata. Output filenames include a digest of the full Maven coordinate to prevent slug collisions.

Acquisition runs only after a trusted merged same-repository PR, a push to main or a manual dispatch on main. Every request requires `GLAFIRA_APPROVED_HTTPS_PROXY`; PR code never receives the proxy secret.
