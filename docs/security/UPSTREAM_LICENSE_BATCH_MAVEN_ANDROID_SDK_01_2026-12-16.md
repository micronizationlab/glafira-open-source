# Version-pinned Maven license evidence — Android SDK batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Five Google Testing Platform artifacts — Android SDK EULA

The exact 0.0.9-alpha02 Maven metadata records the license as `Android Software Development Kit License Agreement` for each of the following artifacts:

1. `pkg:maven/com.google.testing.platform/android-device-provider-local@0.0.9-alpha02?type=jar` — [artifact record](https://mvnrepository.com/artifact/com.google.testing.platform/android-device-provider-local/0.0.9-alpha02)
2. `pkg:maven/com.google.testing.platform/android-driver-instrumentation@0.0.9-alpha02?type=jar` — [artifact record](https://mvnrepository.com/artifact/com.google.testing.platform/android-driver-instrumentation/0.0.9-alpha02)
3. `pkg:maven/com.google.testing.platform/android-test-plugin@0.0.9-alpha02?type=jar` — [artifact record](https://mvnrepository.com/artifact/com.google.testing.platform/android-test-plugin/0.0.9-alpha02)
4. `pkg:maven/com.google.testing.platform/core@0.0.9-alpha02?type=jar` — [artifact record](https://mvnrepository.com/artifact/com.google.testing.platform/core/0.0.9-alpha02)
5. `pkg:maven/com.google.testing.platform/launcher@0.0.9-alpha02?type=jar` — [artifact record](https://mvnrepository.com/artifact/com.google.testing.platform/launcher/0.0.9-alpha02)

Each record points to the exact Google Maven POM and Google's official [Android Software Development Kit License Agreement](https://developer.android.com/studio/terms). The agreement page is dated April 28, 2026. A local reference note records the link, date and material scope clauses: [Android-SDK-License-Agreement-reference-2026-04-28.md](../licenses/upstream/Android-SDK-License-Agreement-reference-2026-04-28.md).

This is a proprietary SDK agreement, not an open-source license. The reference note deliberately links to Google's mutable controlling text rather than copying the full agreement. In particular, section 3.1 limits SDK use to developing applications for compatible Android implementations; section 3.4 restricts redistribution; section 3.5 preserves the separate terms of open-source components.

## Apache-licensed companion artifact

`pkg:maven/com.google.testing.platform/core-proto@0.0.9-alpha02?type=jar` has a distinct Maven metadata entry identifying Apache License 2.0: [artifact record](https://mvnrepository.com/artifact/com.google.testing.platform/core-proto/0.0.9-alpha02). The canonical full Apache-2.0 text is attached through the SPDX copy already in the repository.

## Unresolved Android annotations artifact

`pkg:maven/com.google.android/annotations@4.1.1.4?type=jar` has an artifact POM that says the source code is Apache-2.0 but explicitly warns that the Android SDK EULA restricts distribution of the SDK binaries. The ledger keeps this artifact not confirmed: the source-code license alone does not establish the terms governing the published binary. The official EULA reference is attached for review.

## Scope boundary

Six Google Testing Platform records are verified at the license-identity level (five EULA, one Apache-2.0). The Android annotations binary remains unresolved. No dependency, lockfile, application code, workflow, CI policy or SPDX expression is changed.
