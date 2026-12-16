# Upstream license evidence batch — Maven Apache-2.0 artifacts (2026-12-16)

This is an incremental evidence-only addition to PR #810. It records exact Maven coordinates and artifact-specific POM locations for seven SBOM components whose declared SPDX expression is Apache-2.0. The canonical Apache-2.0 text is stored once and referenced by all seven rows.

## Stored license text

- File: `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
- License: Apache License 2.0
- Canonical text URL: https://www.apache.org/licenses/LICENSE-2.0.txt
- The stored text is the complete Apache-2.0 text distributed in the JNA 5.6.0 upstream release as its `AL2.0` alternative; the contents are the canonical Apache-2.0 terms.

## Exact artifact records

| Maven coordinate | POM | Metadata cross-check |
|---|---|---|
| `androidx.activity:activity:1.10.1` | [upstream POM](https://dl.google.com/dl/android/maven2/androidx/activity/activity/1.10.1/activity-1.10.1.pom) | [artifact metadata](https://mvnrepository.com/artifact/androidx.activity/activity/1.10.1) |
| `androidx.lifecycle:lifecycle-runtime:2.8.7` | [upstream POM](https://dl.google.com/dl/android/maven2/androidx/lifecycle/lifecycle-runtime/2.8.7/lifecycle-runtime-2.8.7.pom) | [artifact metadata](https://mvnrepository.com/artifact/androidx.lifecycle/lifecycle-runtime/2.8.7) |
| `androidx.lifecycle:lifecycle-runtime-android:2.8.7` | [upstream POM](https://dl.google.com/dl/android/maven2/androidx/lifecycle/lifecycle-runtime-android/2.8.7/lifecycle-runtime-android-2.8.7.pom) | [artifact metadata](https://mvnrepository.com/artifact/androidx.lifecycle/lifecycle-runtime-android/2.8.7) |
| `androidx.compose.ui:ui-android:1.7.7` | [upstream POM](https://dl.google.com/dl/android/maven2/androidx/compose/ui/ui-android/1.7.7/ui-android-1.7.7.pom) | [artifact metadata](https://mvnrepository.com/artifact/androidx.compose.ui/ui-android/1.7.7) |
| `androidx.compose.ui:ui-util-android:1.7.7` | [upstream POM](https://dl.google.com/dl/android/maven2/androidx/compose/ui/ui-util-android/1.7.7/ui-util-android-1.7.7.pom) | [artifact metadata](https://mvnrepository.com/artifact/androidx.compose.ui/ui-util-android/1.7.7) |
| `com.google.guava:guava:32.0.1-jre` | [upstream POM](https://repo1.maven.org/maven2/com/google/guava/guava/32.0.1-jre/guava-32.0.1-jre.pom) | [artifact metadata](https://mvnrepository.com/artifact/com.google.guava/guava/32.0.1-jre) |
| `io.grpc:grpc-core:1.57.0` | [upstream POM](https://repo1.maven.org/maven2/io/grpc/grpc-core/1.57.0/grpc-core-1.57.0.pom) | [artifact metadata](https://mvnrepository.com/artifact/io.grpc/grpc-core/1.57.0) |

AndroidX's upstream Maven publication logic declares "The Apache Software License, Version 2.0" and the Apache license URL in generated POM metadata. The artifact pages above independently report Apache 2.0 for the exact versions recorded. See the AndroidX upstream POM-generation implementation: https://android.googlesource.com/platform/frameworks/support/+/ff4326938614668c130822f34d1069f0f9437c59/buildSrc/private/src/main/kotlin/androidx/build/MavenUploadHelper.kt

## Scope and limitations

Only the evidence CSV, this manifest, and the shared license text are changed. No dependencies, lockfiles, SBOMs, source code, NOTICE, workflow, or CI settings are changed. This records license evidence; it is not a legal compatibility or distribution-clearance conclusion.
