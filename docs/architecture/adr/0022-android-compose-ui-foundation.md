# ADR-0022: Android Compose UI foundation

- **Status:** Accepted for Stage 1 Android UI implementation
- **Date:** 2026-12-14
- **Decision owners:** repository owner / GLAFIRA
- **Related issue:** #496
- **Supersedes:** none

## Context

The Android client had a single View-based Activity. The project already accepted Jetpack Compose as its Android UI baseline, but no Compose plugin or runtime dependencies were installed. Replacing it with another hand-built widget/navigation system would duplicate maintained AndroidX capabilities and create avoidable maintenance cost.

The existing product toolchain is AGP 8.7.3, Kotlin 2.0.21, Gradle 8.9 and compileSdk 35. The Android client must preserve device-local note storage, ZXing Activity Result pairing, proof-bound Bridge sessions, Core Lite-authoritative shared reads, and lifecycle-safe outbox scheduling.

## Decision

Use maintained AndroidX components as the implementation, not as a candidate-only list:

- Kotlin Compose compiler Gradle plugin 2.0.21, matching Kotlin 2.0.21.
- Compose BOM 2025.01.01, pinning the Compose UI family to stable 1.7.7 and Material 3 1.3.1.
- Material 3 for standard controls, layout and theming.
- Navigation Compose 2.8.8 for the Notes / Connect / Shared destinations.
- Activity Compose 1.10.1 for the ComponentActivity.setContent host.
- Lifecycle Runtime Compose 2.8.7 for lifecycle-aware StateFlow collection.
- AndroidX Lifecycle ViewModel with a presentation-only state model. Durable records and credentials remain in existing stores; no credential or QR token is placed in SavedStateHandle, navigation arguments or persisted UI state.

Use the Gradle Version Catalog and exact versions. Do not upgrade AGP, Kotlin, Gradle or compileSdk merely to consume the newest Compose release. The selected BOM is a compatibility pin for the current toolchain, not a claim that it is the latest release.

## Reuse-first evaluation

| Capability | Selected reusable block | Why it is used |
|---|---|---|
| UI composition | Jetpack Compose UI 1.7.7 | Official native Kotlin declarative UI foundation already accepted by the project |
| Standard controls and theme | Material 3 1.3.1 | Maintained ready-made controls; avoids bespoke widgets |
| Screen navigation | Navigation Compose 2.8.8 | Maintained back stack, route and lifecycle integration; avoids custom navigation |
| Activity integration | Activity Compose 1.10.1 | Official setContent host; reuses the existing AndroidX Activity 1.10.1 family used by QR ScanContract |
| UI state lifecycle | Lifecycle Runtime Compose 2.8.7 + ViewModel | Lifecycle-aware collection and configuration-change retention without persisting secrets |

No second UI framework, WebView, Flutter, React Native, custom navigation engine or new network/data authority is introduced.

## Alternatives and rejected options

| Alternative | Disposition | Evidence / reason |
|---|---|---|
| Keep the current Android Views screen | Rejected for the Stage 1 shell | It leaves the accepted Compose baseline unused and retains the monolithic imperative Activity identified by Issue #496. Existing domain stores and Bridge clients are retained; only presentation is migrated. |
| Build a custom navigation/state/widget layer | Rejected | Navigation Compose, Material 3 and Lifecycle Runtime Compose already provide maintained implementations for the required capabilities. A custom equivalent would duplicate back-stack, accessibility, lifecycle and UI control behavior. |
| Flutter, React Native or a WebView shell | Rejected | The Stage 1 Android boundary is native Kotlin. These options add another runtime and bridge surface without solving a requirement unavailable in AndroidX. |
| Adopt the newest Compose BOM with a simultaneous Android toolchain upgrade | Deferred / rejected for this task | The current AGP 8.7.3, Kotlin 2.0.21, Gradle 8.9 and compileSdk 35 stack is already established. The selected stable BOM provides the required components without coupling the UI migration to a separate toolchain upgrade. |
| Defer UI migration | Rejected | It blocks maintainable screen boundaries and the next Android chat UI work. |

## Verification, resource and migration plan

The implementation proof is the real Compose root, three navigation destinations, Material 3 controls, lifecycle-aware ViewModel collection, and Compose UI tests for navigation, note editing and deletion confirmation. CI must compile the app, test APK and JVM suite and verify the exact dependency graph. The existing API 33 instrumentation readiness manifest remains unchanged; tests not executed by the readiness-gated lane are not reported as passed.

Compose adds runtime and APK size compared with the previous Views-only screen. No battery, memory or rendering benchmark is claimed here. Measure cold start, first frame, navigation, note editing, memory and APK/AAB size on the Realme 8i reference device before marking physical-device acceptance complete. Keep accessibility semantics available through standard Compose Material controls and verify them with UI tests and the later readiness-gated emulator run.

The migration keeps minSdk 26, targetSdk 35, Java 17, the Bridge protocol, note database schema, outbox, QR scanner contract and Core Lite authority unchanged. The UI can be rolled back by reverting this focused PR; no database migration or durable state format change is introduced. New UI state is in-memory only, while notes and trusted-device data remain in their existing stores.

## Consequences and boundaries

- MainActivity hosts the Compose root and platform Activity Result launcher only; screen rendering is in composables.
- Notes, Connect and Shared are separate navigation destinations. Note editing is transient screen state; note contents persist only through PrivateNotesStore.
- QR payload credentials remain ephemeral in memory and are not exposed to Compose state or saved state. The explicit owner confirmation remains the only path to a pairing claim.
- Shared item details are still fetched through SharedReadClient; the UI cannot become an alternate authority or trust cached data as current.
- Device-session guidance continues to come from DeviceSessionPresenter; local disconnect continues to state that remote trust is not revoked.
- Compose UI tests are added, while the existing instrumentation readiness gate remains unchanged. No instrumentation readiness attestation is inferred from the UI migration.
- The new Android dependency graph must be generated and reviewed through the existing lockfile and SHA-256 verification workflow before merge.

## Evidence and upstream references

- [Jetpack Compose BOM](https://developer.android.com/develop/ui/compose/bom)
- [Compose compiler Gradle plugin](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler)
- [AndroidX stable releases](https://developer.android.com/jetpack/androidx/versions/stable-channel)
- [Navigation Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Activity Compose](https://developer.android.com/jetpack/androidx/releases/activity)
- [Lifecycle](https://developer.android.com/jetpack/androidx/releases/lifecycle)
