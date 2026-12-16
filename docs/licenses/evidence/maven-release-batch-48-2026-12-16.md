# Version-pinned Maven license evidence batch — 48 components

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
Register: `docs/dependencies/sbom-notice-evidence.csv`

This change updates 48 existing Maven SBOM records. It adds no dependencies and does not alter SBOM license expressions. Each updated row retains its exact PURL/version, archived upstream license-text path, and version-specific upstream source URL.

## Evidence groups

- **Google ecosystem (9):** Gson 2.10.1; Error Prone annotations 2.18.0; Guava FailureAccess 1.0.1; Guava ListenableFuture 1.0 and 9999 placeholder; J2ObjC annotations 2.8; ZXing Core 3.4.1; JourneyApps ZXing Embedded 4.3.0; Commons IO 2.13.0. The CSV links each component to its version-pinned upstream license text.
- **gRPC Java (6):** grpc-api, grpc-context, grpc-netty, grpc-protobuf-lite, grpc-protobuf, and grpc-stub at 1.57.0. The release-matched gRPC LICENSE and NOTICE are stored and linked in each row.
- **Netty (11):** netty-buffer, netty-codec-http2, netty-codec-http, netty-codec-socks, netty-codec, netty-common, netty-handler-proxy, netty-handler, netty-resolver, netty-transport-native-unix-common, and netty-transport at 4.1.93.Final. The release-matched LICENSE.txt and NOTICE.txt are stored and linked in each row.
- **kotlinx.coroutines (10):** Android, BOM, core, core-jvm, and test artifacts at 1.6.4, 1.7.1, and 1.7.3. Each row points to the matching release-tagged LICENSE.
- **Kotlin stdlib/reflect (11):** stdlib, stdlib-common, stdlib-jdk7, stdlib-jdk8, and reflect at the exact versions in the SBOM. Each row points to the matching Kotlin release LICENSE. The Kotlin license README's third-party compiler exceptions remain documented; this batch does not mark compiler artifacts as verified.
- **Perfmark (1):** perfmark-api 0.26.0, with its version-matched upstream license text.

## Important scope boundary

The evidence register now binds these 48 existing PURLs to version-pinned upstream project license texts. This batch does **not** claim that an individual Maven POM has been separately archived for every artifact. Where artifact-specific POM capture remains outstanding, that limitation must be addressed in a later evidence pass rather than hidden or inferred away. No unresolved Android SDK EULA, JNA, javax.annotation, or other contradictory records are changed by this PR.

## Review

- 48 existing component records updated.
- No dependency graph, lockfile, application code, or SPDX expression changes.
- One independent task: version-pinned Maven upstream license evidence.
