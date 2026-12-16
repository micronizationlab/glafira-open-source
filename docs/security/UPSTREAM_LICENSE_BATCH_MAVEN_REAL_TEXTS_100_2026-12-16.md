# Upstream license text batch — 100 Maven components (2026-12-16)

This batch binds 100 exact Maven PURLs from `android-gradle.cdx.json` to complete upstream license texts stored in this repository.

## Upstream texts captured

- AndroidX: upstream `LICENSE.txt`; AndroidX Maven publisher implementation sets Apache-2.0 as POM license metadata.
- Kotlin: version-matched upstream `license/LICENSE.txt` and upstream `license/README.md`. The README lists third-party exceptions in parts of compiler distributions; Apache-2.0 is not asserted as the only license for every embedded subcomponent.
- kotlinx.coroutines: version-matched `LICENSE.txt`.
- Netty: version-matched `LICENSE.txt` and `NOTICE.txt`.
- gRPC Java: version-matched `LICENSE` and `NOTICE.txt`.
- Guava, Gson, J2ObjC, ZXing, PerfMark, Commons IO, Error Prone, and JourneyApps: upstream version-tagged LICENSE/COPYING files.
- Android Tools / UTP: the complete Apache-2.0 text is stored in `Apache-2.0-LICENSE.txt`; official Android Tools source and a module NOTICE were checked. Exact artifact POM bodies were not archived; this is stated in each affected row.

## Evidence boundary

A complete upstream license text is stored and linked for every listed component. This does **not** mean every JAR/AAR was unpacked or every POM body was archived. Where evidence is project-level rather than artifact-POM-level, the CSV status says so. Kotlin's upstream README is retained because it documents embedded third-party code exceptions.

## Source license files

- AndroidX: https://raw.githubusercontent.com/androidx/androidx/androidx-main/LICENSE.txt
- Kotlin: https://github.com/JetBrains/kotlin/tree/v2.0.21/license
- kotlinx.coroutines: https://github.com/Kotlin/kotlinx.coroutines/tree/1.7.3
- Netty: https://github.com/netty/netty/tree/netty-4.1.93.Final
- gRPC Java: https://github.com/grpc/grpc-java/tree/v1.57.0
- Guava: https://github.com/google/guava/tree/v32.0.1
- Gson: https://github.com/google/gson/tree/gson-parent-2.10.1
- J2ObjC: https://github.com/google/j2objc/tree/2.8
- ZXing: https://github.com/zxing/zxing/tree/zxing-3.4.1
- PerfMark: https://github.com/perfmark/perfmark/tree/v0.26.0
- Commons IO: https://github.com/apache/commons-io/tree/rel/commons-io-2.13.0
- Error Prone: https://github.com/google/error-prone/tree/v2.18.0
- JourneyApps: https://github.com/journeyapps/zxing-android-embedded/tree/v4.3.0
- Android Tools: https://android.googlesource.com/platform/tools/base/
- Android Tools UTP NOTICE checked: https://android.googlesource.com/platform/tools/base/+/c93bc95901649b470783fe8f6a9df4aeb3a9fcde/utp/android-device-provider-profile-proto/NOTICE
- AndroidX Maven publisher: https://android.googlesource.com/platform/frameworks/support/+/ff4326938614668c130822f34d1069f0f9437c59/buildSrc/private/src/main/kotlin/androidx/build/MavenUploadHelper.kt

## Component-to-license bindings

1. `pkg:maven/androidx.compose/compose-bom@2025.01.01?type=jar` → `docs/licenses/upstream/AndroidX-LICENSE.txt`
2. `pkg:maven/androidx.test/rules@1.6.1?type=jar` → `docs/licenses/upstream/AndroidX-LICENSE.txt`
3. `pkg:maven/androidx.test/runner@1.6.2?type=jar` → `docs/licenses/upstream/AndroidX-LICENSE.txt`
4. `pkg:maven/androidx.tracing/tracing@1.0.0?type=jar` → `docs/licenses/upstream/AndroidX-LICENSE.txt`
5. `pkg:maven/androidx.tracing/tracing@1.1.0?type=jar` → `docs/licenses/upstream/AndroidX-LICENSE.txt`
6. `pkg:maven/androidx.versionedparcelable/versionedparcelable@1.1.1?type=jar` → `docs/licenses/upstream/AndroidX-LICENSE.txt`
7. `pkg:maven/com.android.tools.ddms/ddmlib@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
8. `pkg:maven/com.android.tools.emulator/proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
9. `pkg:maven/com.android.tools.utp/android-device-provider-ddmlib-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
10. `pkg:maven/com.android.tools.utp/android-device-provider-ddmlib@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
11. `pkg:maven/com.android.tools.utp/android-device-provider-gradle-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
12. `pkg:maven/com.android.tools.utp/android-device-provider-gradle@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
13. `pkg:maven/com.android.tools.utp/android-device-provider-profile-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
14. `pkg:maven/com.android.tools.utp/android-device-provider-profile@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
15. `pkg:maven/com.android.tools.utp/android-test-plugin-host-additional-test-output-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
16. `pkg:maven/com.android.tools.utp/android-test-plugin-host-additional-test-output@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
17. `pkg:maven/com.android.tools.utp/android-test-plugin-host-apk-installer-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
18. `pkg:maven/com.android.tools.utp/android-test-plugin-host-apk-installer@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
19. `pkg:maven/com.android.tools.utp/android-test-plugin-host-coverage-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
20. `pkg:maven/com.android.tools.utp/android-test-plugin-host-coverage@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
21. `pkg:maven/com.android.tools.utp/android-test-plugin-host-device-info-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
22. `pkg:maven/com.android.tools.utp/android-test-plugin-host-device-info@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
23. `pkg:maven/com.android.tools.utp/android-test-plugin-host-emulator-control-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
24. `pkg:maven/com.android.tools.utp/android-test-plugin-host-emulator-control@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
25. `pkg:maven/com.android.tools.utp/android-test-plugin-host-logcat-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
26. `pkg:maven/com.android.tools.utp/android-test-plugin-host-logcat@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
27. `pkg:maven/com.android.tools.utp/android-test-plugin-host-retention-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
28. `pkg:maven/com.android.tools.utp/android-test-plugin-host-retention@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
29. `pkg:maven/com.android.tools.utp/android-test-plugin-result-listener-gradle-proto@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
30. `pkg:maven/com.android.tools.utp/android-test-plugin-result-listener-gradle@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
31. `pkg:maven/com.android.tools.utp/utp-common@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
32. `pkg:maven/com.android.tools/annotations@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
33. `pkg:maven/com.android.tools/common@31.7.3?type=jar` → `docs/licenses/upstream/Apache-2.0-LICENSE.txt`
34. `pkg:maven/com.google.code.gson/gson@2.10.1?type=jar` → `docs/licenses/upstream/Gson-LICENSE.txt`
35. `pkg:maven/com.google.errorprone/error_prone_annotations@2.18.0?type=jar` → `docs/licenses/upstream/Error-Prone-COPYING.txt`
36. `pkg:maven/com.google.guava/failureaccess@1.0.1?type=jar` → `docs/licenses/upstream/Guava-LICENSE.txt`
37. `pkg:maven/com.google.guava/listenablefuture@1.0?type=jar` → `docs/licenses/upstream/Guava-LICENSE.txt`
38. `pkg:maven/com.google.guava/listenablefuture@9999.0-empty-to-avoid-conflict-with-guava?type=jar` → `docs/licenses/upstream/Guava-LICENSE.txt`
39. `pkg:maven/com.google.j2objc/j2objc-annotations@2.8?type=jar` → `docs/licenses/upstream/J2ObjC-LICENSE.txt`
40. `pkg:maven/com.google.zxing/core@3.4.1?type=jar` → `docs/licenses/upstream/ZXing-LICENSE.txt`
41. `pkg:maven/com.journeyapps/zxing-android-embedded@4.3.0?type=jar` → `docs/licenses/upstream/JourneyApps-COPYING.txt`
42. `pkg:maven/commons-io/commons-io@2.13.0?type=jar` → `docs/licenses/upstream/Commons-IO-LICENSE.txt`
43. `pkg:maven/io.grpc/grpc-api@1.57.0?type=jar` → `docs/licenses/upstream/gRPC-LICENSE.txt`
44. `pkg:maven/io.grpc/grpc-context@1.57.0?type=jar` → `docs/licenses/upstream/gRPC-LICENSE.txt`
45. `pkg:maven/io.grpc/grpc-netty@1.57.0?type=jar` → `docs/licenses/upstream/gRPC-LICENSE.txt`
46. `pkg:maven/io.grpc/grpc-protobuf-lite@1.57.0?type=jar` → `docs/licenses/upstream/gRPC-LICENSE.txt`
47. `pkg:maven/io.grpc/grpc-protobuf@1.57.0?type=jar` → `docs/licenses/upstream/gRPC-LICENSE.txt`
48. `pkg:maven/io.grpc/grpc-stub@1.57.0?type=jar` → `docs/licenses/upstream/gRPC-LICENSE.txt`
49. `pkg:maven/io.netty/netty-buffer@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
50. `pkg:maven/io.netty/netty-codec-http2@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
51. `pkg:maven/io.netty/netty-codec-http@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
52. `pkg:maven/io.netty/netty-codec-socks@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
53. `pkg:maven/io.netty/netty-codec@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
54. `pkg:maven/io.netty/netty-common@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
55. `pkg:maven/io.netty/netty-handler-proxy@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
56. `pkg:maven/io.netty/netty-handler@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
57. `pkg:maven/io.netty/netty-resolver@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
58. `pkg:maven/io.netty/netty-transport-native-unix-common@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
59. `pkg:maven/io.netty/netty-transport@4.1.93.Final?type=jar` → `docs/licenses/upstream/Netty-LICENSE.txt`
60. `pkg:maven/io.perfmark/perfmark-api@0.26.0?type=jar` → `docs/licenses/upstream/PerfMark-LICENSE.txt`
61. `pkg:maven/org.jetbrains.kotlin/kotlin-build-common@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
62. `pkg:maven/org.jetbrains.kotlin/kotlin-build-tools-api@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
63. `pkg:maven/org.jetbrains.kotlin/kotlin-build-tools-impl@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
64. `pkg:maven/org.jetbrains.kotlin/kotlin-compiler-embeddable@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
65. `pkg:maven/org.jetbrains.kotlin/kotlin-compiler-runner@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
66. `pkg:maven/org.jetbrains.kotlin/kotlin-compose-compiler-plugin-embeddable@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
67. `pkg:maven/org.jetbrains.kotlin/kotlin-daemon-client@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
68. `pkg:maven/org.jetbrains.kotlin/kotlin-daemon-embeddable@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
69. `pkg:maven/org.jetbrains.kotlin/kotlin-klib-commonizer-embeddable@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
70. `pkg:maven/org.jetbrains.kotlin/kotlin-reflect@1.6.10?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
71. `pkg:maven/org.jetbrains.kotlin/kotlin-script-runtime@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
72. `pkg:maven/org.jetbrains.kotlin/kotlin-scripting-common@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
73. `pkg:maven/org.jetbrains.kotlin/kotlin-scripting-compiler-embeddable@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
74. `pkg:maven/org.jetbrains.kotlin/kotlin-scripting-compiler-impl-embeddable@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
75. `pkg:maven/org.jetbrains.kotlin/kotlin-scripting-jvm@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
76. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib-common@1.8.22?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
77. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib-common@1.9.20?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
78. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib-common@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
79. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib-jdk7@1.8.20?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
80. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib-jdk7@1.9.20?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
81. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib-jdk8@1.8.20?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
82. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib-jdk8@1.9.20?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
83. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib@1.8.22?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
84. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib@1.9.20?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
85. `pkg:maven/org.jetbrains.kotlin/kotlin-stdlib@2.0.21?type=jar` → `docs/licenses/upstream/Kotlin-LICENSE.txt`
86. `pkg:maven/org.jetbrains.kotlinx/atomicfu@0.21.0?type=jar` → `docs/licenses/upstream/kotlinx-atomicfu-0.21.0-LICENSE.txt` + `docs/licenses/upstream/Apache-2.0-LICENSE.txt` (corrected: Kotlin/kotlinx-atomicfu tag `0.21.0`; prior kotlinx.coroutines binding removed)
87. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-android@1.7.3?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
88. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-bom@1.6.4?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
89. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-bom@1.7.1?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
90. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-bom@1.7.3?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
91. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-core-jvm@1.6.4?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
92. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-core-jvm@1.7.1?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
93. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-core-jvm@1.7.3?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
94. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-core@1.6.4?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
95. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-core@1.7.3?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
96. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-test-jvm@1.7.3?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
97. `pkg:maven/org.jetbrains.kotlinx/kotlinx-coroutines-test@1.7.3?type=jar` → `docs/licenses/upstream/Kotlinx-Coroutines-LICENSE.txt`
98. `pkg:maven/org.jetbrains.kotlinx/kotlinx-serialization-bom@1.6.3?type=jar` → `docs/licenses/upstream/kotlinx-serialization-1.6.3-LICENSE.txt` (corrected: Kotlin/kotlinx.serialization tag v1.6.3; prior kotlinx.coroutines binding removed)
99. `pkg:maven/org.jetbrains.kotlinx/kotlinx-serialization-core-jvm@1.6.3?type=jar` → `docs/licenses/upstream/kotlinx-serialization-1.6.3-LICENSE.txt` (corrected: Kotlin/kotlinx.serialization tag v1.6.3; prior kotlinx.coroutines binding removed)
100. `pkg:maven/org.jetbrains.kotlinx/kotlinx-serialization-core@1.6.3?type=jar` → `docs/licenses/upstream/kotlinx-serialization-1.6.3-LICENSE.txt` (corrected: Kotlin/kotlinx.serialization tag v1.6.3; prior kotlinx.coroutines binding removed)

## Scope

Only the SBOM evidence CSV, this manifest, and upstream license/NOTICE text files are changed. No source code, dependencies, lockfiles, SBOM generation inputs, workflows, CI, provider status, or application behavior changes.
