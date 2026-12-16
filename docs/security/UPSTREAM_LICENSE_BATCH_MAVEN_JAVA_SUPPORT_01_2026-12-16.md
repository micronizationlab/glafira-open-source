# Version-pinned Maven license evidence — Java support batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verified artifacts

### 1. `pkg:maven/org.codehaus.mojo/animal-sniffer-annotations@1.23?type=jar`

- Exact upstream release tag: [mojohaus/animal-sniffer 1.23](https://github.com/mojohaus/animal-sniffer/tree/1.23), resolved to commit `bae24234f6611b434d250ef47bbba101f3f2781b`.
- Exact module POM: [animal-sniffer-annotations/pom.xml](https://github.com/mojohaus/animal-sniffer/blob/bae24234f6611b434d250ef47bbba101f3f2781b/animal-sniffer-annotations/pom.xml) sets module version `1.23`; root POM declares MIT.
- Complete upstream [LICENSE](https://github.com/mojohaus/animal-sniffer/blob/bae24234f6611b434d250ef47bbba101f3f2781b/LICENSE) archived byte-for-byte.

### 2. `pkg:maven/org.jetbrains/annotations@13.0?type=jar`

- Exact artifact version and license metadata: [Maven Repository 13.0 record](https://mvnrepository.com/artifact/org.jetbrains/annotations/13.0) identifies Apache 2.0 and links the Maven Central POM.
- Complete standardized Apache-2.0 text is attached through the canonical SPDX file already in this repository.

### 3. `pkg:maven/org.jetbrains.intellij.deps/trove4j@1.0.20200330?type=jar`

- Exact artifact version and license metadata: [Maven Repository 1.0.20200330 record](https://mvnrepository.com/artifact/org.jetbrains.intellij.deps/trove4j/1.0.20200330) identifies LGPL 2.1 and links the Maven Central POM.
- Complete LGPL-2.1-only text is archived from the official SPDX license-list-data v3.29.0 release as [LGPL-2.1-only-LICENSE-SPDX-3.29.0.txt](../licenses/upstream/LGPL-2.1-only-LICENSE-SPDX-3.29.0.txt).

## Unresolved upstream/SBOM license conflict — JNA 5.6.0

Affected PURLs:
- `pkg:maven/net.java.dev.jna/jna@5.6.0?type=jar`
- `pkg:maven/net.java.dev.jna/jna-platform@5.6.0?type=jar`

The exact upstream [JNA 5.6.0 LICENSE notice](https://github.com/java-native-access/jna/blob/3d397b88e369f35637355b0b68eee23c670328a6/LICENSE) explicitly states that JNA is dual-licensed under two alternative licenses: LGPL 2.1 or later **OR** Apache License 2.0. The Maven artifact metadata also lists both alternatives.

The existing SBOM rows instead contain `LGPL-2.1-only AND Apache-2.0`. That differs in both the operator (`AND` versus `OR`) and the LGPL version qualifier (`only` versus `or-later`). The ledger therefore keeps both records **not confirmed** and records the conflict rather than silently rewriting the SBOM. The upstream notice and complete canonical LGPL-2.1-or-later and Apache-2.0 texts are archived for owner review.

## Scope boundary

Three Maven records are verified. Two JNA records remain explicitly unresolved. No SBOM component expression, dependency, lockfile, application code, workflow or CI policy is changed.
