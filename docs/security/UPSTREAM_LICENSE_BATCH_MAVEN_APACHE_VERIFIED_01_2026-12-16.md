# Version-pinned Maven license evidence — Apache batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## 1. `pkg:maven/com.google.crypto.tink/tink@1.7.0?type=jar`

- Exact artifact version and license metadata: [Maven Repository 1.7.0 record](https://mvnrepository.com/artifact/com.google.crypto.tink/tink/1.7.0) identifies Apache License 2.0 and links the Maven Central POM.
- Upstream source release: [tink-crypto/tink v1.7.0](https://github.com/tink-crypto/tink/tree/v1.7.0), resolved to commit `27b061bb9ed1af1a6f538410bff443290e427e66`.
- Exact source [LICENSE](https://github.com/tink-crypto/tink/blob/27b061bb9ed1af1a6f538410bff443290e427e66/LICENSE) archived as [tink-1.7.0-LICENSE-APACHE-2.0.txt](../licenses/upstream/tink-1.7.0-LICENSE-APACHE-2.0.txt).

## 2. `pkg:maven/com.squareup/javawriter@2.1.1?type=jar`

- Exact artifact version and license metadata: [Maven Repository 2.1.1 record](https://mvnrepository.com/artifact/com.squareup/javawriter/2.1.1) identifies Apache 2.0 and links the exact Maven Central POM.
- The full standardized Apache-2.0 text is attached through the canonical SPDX copy: [Apache-2.0-LICENSE-SPDX-3.29.0.txt](../licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt).

## 3. `pkg:maven/com.vaadin.external.google/android-json@0.0.20131108.vaadin1?type=jar`

- Exact artifact version and license metadata: [Maven Repository artifact record](https://mvnrepository.com/artifact/com.vaadin.external.google/android-json/0.0.20131108.vaadin1) identifies Apache 2.0 and links the exact Maven Central POM.
- Artifact description identifies the library as the Android SDK's org.json-compatible implementation. The full standardized Apache-2.0 text is attached through the canonical SPDX copy above.

## 4. `pkg:maven/com.google.api.grpc/proto-google-common-protos@2.17.0?type=jar`

- Exact artifact version and license metadata: [Maven Repository 2.17.0 record](https://mvnrepository.com/artifact/com.google.api.grpc/proto-google-common-protos/2.17.0) identifies Apache 2.0 and links the exact Maven Central POM.
- The full standardized Apache-2.0 text is attached through the canonical SPDX copy above.

## Scope boundary

Only these four pending Maven evidence rows are updated. The existing Apache-2.0 SPDX text is reused for the three artifacts whose exact source repositories do not ship a distinct license file in this evidence batch; the Tink upstream LICENSE is archived exactly. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
