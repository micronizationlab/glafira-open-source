# Version-pinned upstream Maven license evidence — batch 02

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/android-gradle.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Two previously unconfirmed Maven PURLs are bound to version-specific upstream release sources. For each record, the exact upstream release tag, version metadata, license declaration, and complete upstream license text were inspected. The exact upstream license text is archived byte-for-byte in `docs/licenses/upstream/`. The original SBOM license expression is preserved verbatim.

## Verified components

### 1. `pkg:maven/com.google.protobuf/protobuf-java@3.22.3?type=jar`

- SBOM component: `protobuf-java`, version `3.22.3`.
- SBOM expression: `BSD-3-Clause` (unchanged).
- Upstream release tag: [protocolbuffers/protobuf v22.3](https://github.com/protocolbuffers/protobuf/tree/v22.3).
- Tag resolves to commit: `482156c0f96dd670b9f1ba4f946e66edeb04535f`.
- Exact Maven publication metadata: [java/pom.xml](https://github.com/protocolbuffers/protobuf/blob/v22.3/java/pom.xml) declares artifact parent version `3.22.3` and license `BSD-3-Clause`.
- Complete upstream license: [LICENSE](https://github.com/protocolbuffers/protobuf/blob/v22.3/LICENSE).
- Archived exact text: [protobuf-java-3.22.3-LICENSE-BSD-3-Clause.txt](../licenses/upstream/protobuf-java-3.22.3-LICENSE-BSD-3-Clause.txt).

### 2. `pkg:maven/org.jetbrains/annotations@23.0.0?type=jar`

- SBOM component: `annotations`, version `23.0.0`.
- SBOM expression: `Apache-2.0` (unchanged).
- Upstream release tag: [JetBrains/java-annotations 23.0.0](https://github.com/JetBrains/java-annotations/tree/23.0.0).
- Tag resolves to commit: `5d06c0c48e0a4fe44b2bc0d5d3e8b113c7a57de2`.
- Exact version metadata: [gradle.properties](https://github.com/JetBrains/java-annotations/blob/23.0.0/gradle.properties) sets `projectVersion=23.0.0`.
- Maven publication metadata: [build.gradle](https://github.com/JetBrains/java-annotations/blob/23.0.0/build.gradle) publishes group `org.jetbrains`, artifact `annotations`, and Apache-2.0 license metadata.
- Complete upstream license: [LICENSE.txt](https://github.com/JetBrains/java-annotations/blob/23.0.0/LICENSE.txt).
- Archived exact text: [jetbrains-annotations-23.0.0-LICENSE-APACHE-2.0.txt](../licenses/upstream/jetbrains-annotations-23.0.0-LICENSE-APACHE-2.0.txt).

### 3. `pkg:maven/org.checkerframework/checker-qual@3.33.0?type=jar`

- SBOM component: `checker-qual`, version `3.33.0`.
- SBOM expression: `MIT` (unchanged).
- Exact Maven publication metadata: [Maven Central POM and metadata](https://central.sonatype.com/artifact/org.checkerframework/checker-qual/3.33.0) declares version `3.33.0` and `The MIT License`.
- Upstream release tag: [typetools/checker-framework `checker-framework-3.33.0`](https://github.com/typetools/checker-framework/tree/checker-framework-3.33.0), commit `0ed62fc21e930b611ce3100b21e4817cc432846f`.
- Package-specific license: [checker-qual/LICENSE.txt](https://github.com/typetools/checker-framework/blob/checker-framework-3.33.0/checker-qual/LICENSE.txt) identifies the qualifiers component and contains the MIT grant.
- Archived exact text: [checker-qual-3.33.0-LICENSE-MIT.txt](../licenses/upstream/checker-qual-3.33.0-LICENSE-MIT.txt).
- Important scope distinction: this is the MIT-licensed `checker-qual` artifact, not the separate Checker Framework compiler/checker artifact, which has different licensing.

## Scope boundary

Only these two evidence-ledger rows and their exact upstream license-text copies are changed. No package version, dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed. This batch does not claim that the remaining pending inventory is cleared.
