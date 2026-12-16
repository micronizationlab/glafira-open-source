# Version-pinned AndroidX Maven POM evidence

The following six Maven coordinates were checked against their exact-version Maven Repository pages. Each page exposes the exact Google Maven POM URL and declares Apache 2.0 in its license metadata. The upstream AndroidX LICENSE text is archived at `docs/licenses/upstream/androidx-androidx-LICENSE.txt`, captured from commit `be67c760e21e0b0b5985d19c75b176591a632edb` in `androidx/androidx`.

| Coordinate | Published packaging | Exact POM URL | Versioned metadata page | License |
|---|---|---|---|---|
| `androidx.compose:compose-bom:2025.01.01` | `pom` | https://maven.google.com/androidx/compose/compose-bom/2025.01.01/compose-bom-2025.01.01.pom | https://mvnrepository.com/artifact/androidx.compose/compose-bom/2025.01.01 | Apache-2.0 |
| `androidx.test:rules:1.6.1` | `aar` | https://maven.google.com/androidx/test/rules/1.6.1/rules-1.6.1.pom | https://mvnrepository.com/artifact/androidx.test/rules/1.6.1 | Apache-2.0 |
| `androidx.test:runner:1.6.2` | `aar` | https://maven.google.com/androidx/test/runner/1.6.2/runner-1.6.2.pom | https://mvnrepository.com/artifact/androidx.test/runner/1.6.2 | Apache-2.0 |
| `androidx.tracing:tracing:1.0.0` | `aar` | https://maven.google.com/androidx/tracing/tracing/1.0.0/tracing-1.0.0.pom | https://mvnrepository.com/artifact/androidx.tracing/tracing/1.0.0 | Apache-2.0 |
| `androidx.tracing:tracing:1.1.0` | `aar` | https://maven.google.com/androidx/tracing/tracing/1.1.0/tracing-1.1.0.pom | https://mvnrepository.com/artifact/androidx.tracing/tracing/1.1.0 | Apache-2.0 |
| `androidx.versionedparcelable:versionedparcelable:1.1.1` | `aar` | https://maven.google.com/androidx/versionedparcelable/versionedparcelable/1.1.1/versionedparcelable-1.1.1.pom | https://mvnrepository.com/artifact/androidx.versionedparcelable/versionedparcelable/1.1.1 | Apache-2.0 |

**PURL packaging corrections:** the Compose BOM is a POM artifact, not a JAR; the other five are AAR artifacts, not JARs. Their PURLs are corrected accordingly. The direct artifact POMs are linked but are not copied into this repository; the table records the exact POM locations and the version-specific license metadata used for the register update.
