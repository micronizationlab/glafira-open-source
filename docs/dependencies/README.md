# Dependency provenance

The [MVP Glue Pack and Deferred Component Register](GLUE_PACK_MVP.md) consolidates proposed components and the stage gates that trigger their re-evaluation. It is a candidate register, not an installation manifest or implementation claim. Architecture choices remain governed by ADR-0001–0008.

The Android smoke-test module's direct build and instrumentation dependencies are recorded in `dependency-ledger.csv` and `glafira-android-smoke.cdx.json`.

The current CycloneDX file is a manually curated direct-dependency inventory. It is not yet a complete resolved transitive SBOM. Before distributing a release, generate a full SBOM from the resolved Gradle dependency graph, include plugin/build-tool dependencies, verify checksums and licenses, and record human review. "License metadata verified" is not legal approval.

Only dependencies actually selected and resolved to exact versions belong in `dependency-ledger.csv`. Deferred candidates stay in `GLUE_PACK_MVP.md` until a stage gate, technical proof and required approval justify adoption.


## Android dependency disposition: group (c), test-time only

**SBOM:** CycloneDX 1.7, 454 components; SHA-256 00f2144de4c6afe120736d646f940c77d612648fd8b1085ca79d7e63bbe3770a. The CycloneDX component for com.google.android:annotations:4.1.1.4 is enriched from its published POM license declaration (Apache-2.0).

**Runtime proof:** CI run [50473008368](https://github.com/micronizationlab/glafira-open-source/actions/runs/50473008368) completed both releaseRuntimeClasspath and debugRuntimeClasspath successfully. The evidence artifact contains the full reports: [android-runtime-dependency-reports](https://github.com/micronizationlab/glafira-open-source/actions/runs/50473008368/artifacts/17303529016). None of the nine package families below appears in either resolved runtime classpath; they are not packaged into the production APK/AAB through these configurations.

| Package family | releaseRuntimeClasspath | debugRuntimeClasspath | Version evidence outside runtime |
|---|---:|---:|---|
| Netty: netty-codec, netty-codec-http, netty-codec-http2, netty-common, netty-handler, netty-handler-proxy | NO | NO | 4.1.93.Final in legacy UTP 31.7.3 lock entries; 4.1.138.Final in current UTP lock entries |
| com.google.guava:guava | NO | NO | 32.0.1-jre in legacy UTP 31.7.3; 33.7.2-jre in current UTP/build environment |
| com.google.protobuf:protobuf-java | NO | NO | 3.22.3 in legacy UTP 31.7.3; 3.25.5 in current UTP/build environment |
| commons-io:commons-io | NO | NO | 2.13.0 in legacy UTP 31.7.3; 2.14.0 in current UTP/build environment |
| org.apache.commons:commons-compress | NO | NO | 1.26.0 in current build environment |
| org.bouncycastle:bcpkix-jdk18on | NO | NO | 1.85 in current build environment |
| org.bouncycastle:bcprov-jdk18on | NO | NO | 1.85 in current build environment |
| org.bitbucket.b_c:jose4j | NO | NO | 0.9.6 in current build environment |
| org.jdom:jdom2 | NO | NO | 2.0.6.1 in current build environment |

**Disposition:** group (c), test/build-tool-only dependency graph associated with Android Gradle Plugin's Unified Test Platform (UTP), including legacy UTP 31.7.3 lock entries. Current buildEnvironment resolves AGP's UTP work-action API at 32.3.1. The runtime reports also contain com.google.guava:listenablefuture:1.0; that is a separate artifact and does not mean com.google.guava:guava is present in the runtime classpaths.

**CI execution check:** apps/android CI builds :app:assembleDebugAndroidTest and runs JVM :app:testDebugUnitTest; it contains no managedDevices, deviceGroups, connectedAndroidTest, or connectedCheck task. fast-ci gates emulator execution on apps/android/instrumentation-readiness.json, whose current status is blocked. A separate connected test exists for the legacy POC in PR Gate, but that Android job is explicitly disabled for this branch. The isolated SQLite3MC POC job in PR Gate also boots an API 35 emulator and runs connectedDebugAndroidTest, so UTP is executed for that separate POC (AGP 9.3.1; the current buildEnvironment resolves UTP 32.3.1). The vulnerable legacy UTP 31.7.3 entries are not on that POC execution path and are not executed by apps/android CI.

**Removal condition:** remove this group (c) when AGP 9.4.0 or later becomes compatible after Kotlin Gradle Plugin 2.4.20 expands its supported AGP upper bound. **Review date: 2027-01-15.** No OSV suppressions are authorized by this disposition.

The OSV workflow scans only the two real Gradle lockfiles explicitly listed in .github/workflows/dependency-vulnerability-scan.yml. It excludes the settings sentinel, verification metadata, SBOMs, Cargo locks and npm locks as independent OSV inputs. Scanner configuration files containing advisory suppressions have been removed; no OSV suppressions are permitted.

## OSV disposition — explicit lockfile scan, 2026-12-19

Run [50472551993](https://github.com/micronizationlab/glafira-open-source/actions/runs/50472551993) scanned two real Gradle lockfiles with OSV-Scanner 2.7.1. It produced 47 advisory/package records. No ignore configuration was loaded; both prior OSV suppression files have been removed.

| Package/version | Records | Source classification | Disposition |
|---|---:|---|---|
| `com.google.guava:guava 32.0.1-jre` | 1 | Android UTP 31.7.3 internal device-provider/test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `com.google.protobuf:protobuf-java 3.22.3` | 1 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `commons-io:commons-io 2.13.0` | 1 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `io.netty:netty-codec 4.1.93.Final` | 3 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `io.netty:netty-codec-http 4.1.93.Final` | 19 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `io.netty:netty-codec-http2 4.1.93.Final` | 9 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `io.netty:netty-common 4.1.93.Final` | 2 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `io.netty:netty-handler 4.1.93.Final` | 7 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `io.netty:netty-handler-proxy 4.1.93.Final` | 1 | Android UTP 31.7.3 internal test-plugin configurations | Group (c), test-time only; absent from release/debug runtime. |
| `org.apache.commons:commons-lang3 3.14.0` | 2 | Android lint tooling and UTP test-result listener | Build/test tooling only; absent from release/debug runtime. |
| `org.apache.httpcomponents:httpclient 4.5.6` | 1 | Android lint tooling and UTP test-result listener | Build/test tooling only; absent from release/debug runtime. |

The Android test/build-tool findings remain visible to OSV; group (c) is a delivery-scope classification, not an advisory suppression. Review group (c) on **2027-01-15** and remove it when AGP 9.4.0+ is supported after KGP 2.4.20 expands its AGP ceiling. Cargo and npm lockfiles are deliberately outside this Android-only OSV target set; their own locked acquisition checks run separately in the Tauri source-cache workflow.
