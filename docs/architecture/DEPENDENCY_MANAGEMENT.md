# Dependency Management and Native Artifact Policy

**Status:** proposed engineering policy; no framework or dependency is approved by this document.

## 1. General rules

- Add a dependency only after an ADR records the capability, alternatives, exact upstream repository, exact version/revision, direct and transitive licenses, supported targets, maintenance/security evidence, resource cost, and exit path.
- Pin exact versions. Avoid dynamic versions, floating tags, unbounded version ranges, and unverified binary downloads.
- Commit lockfiles and use locked/frozen installation in CI.
- Keep repositories restricted to approved upstream registries. Do not add arbitrary Maven, npm, Cargo, or binary repositories without an ADR.
- Enable dependency verification/checksums and dependency locking where supported by the selected build system.
- Keep build plugins and runtime libraries separately inventoried.
- Generate and retain an SBOM for every distributable build once build manifests exist.
- A version catalog is a version declaration mechanism, not a license, vulnerability, or compatibility audit.

## 2. Candidate lifecycle and stage-gate reactivation

The maintained candidate list is [GLUE_PACK_MVP.md](../dependencies/GLUE_PACK_MVP.md). It combines MVP glue components with specialized/deferred components and records the event that should trigger their next review.

Use these states consistently:

1. `tracked`: captured in the candidate register; no technical conclusion yet.
2. `evaluated`: upstream, license, compatibility, maintenance, security and resource impact reviewed.
3. `selected`: an ADR or explicit approved decision chooses the component for a defined capability and target.
4. `integrated`: exact version is added behind the approved interface and recorded in the dependency ledger.
5. `verified`: required tests, SBOM/provenance checks and acceptance evidence pass.
6. `deferred` / `rejected`: retain the reason and a concrete re-evaluation trigger where applicable.

At every product-stage transition, the project workflow must scan all deferred entries whose trigger is now met and record a disposition. This re-opens evaluation automatically; it does not automatically install packages, change architecture, accept licenses, or bypass owner approval.

The dependency ledger contains only actual resolved dependencies. Candidate lists must not be copied into build manifests or lockfiles.

## 3. Kotlin / Gradle

Jetpack Compose is the accepted Android UI baseline for Stage 1; the current Android shell is still Views-based and should migrate incrementally. When Compose dependencies are introduced, use a Gradle Version Catalog (`gradle/libs.versions.toml`) with exact, verified versions. Do not add speculative Compose versions or bulk-migrate screens in a dependency-only change.

Commit the Gradle Wrapper, wrapper distribution checksum, dependency lockfiles and Gradle dependency-verification metadata. The current Android lock/verification gap is tracked separately in [Issue #527](https://github.com/micronizationlab/glafira-open-source/issues/527).

CI must use dependency locking and verification. Review plugin portal dependencies separately from Maven dependencies. Use platform source sets and explicit target declarations; do not assume an Android-compatible artifact is automatically valid for iOS or desktop.

## 4. Web / Tauri

Stage 1 has selected Tauri 2 + Rust and React/TypeScript/Vite for the Windows Desktop shell. Use the exact versions declared in the current manifests, keep build-time tooling distinct from runtime dependencies, and audit transitive packages. The npm and Cargo lockfiles are not yet committed; [Issue #513](https://github.com/micronizationlab/glafira-open-source/issues/513) tracks making the Desktop graph reproducible.

Tailwind and Radix UI remain unselected. TanStack Query remains an accepted Desktop data-lifecycle/cache direction from ADR-0009, but that architectural direction does not approve a specific version or package integration. Any addition still requires exact-version, license, provenance and lockfile review. Do not add other UI/state/query frameworks merely because React/Tauri are already accepted.

## 5. Rust / C++ and native engines

Native engines are not ordinary Gradle resources. Treat each target build as a separately versioned, reproducible artifact with:
- upstream repository and immutable release/tag/commit;
- build recipe and toolchain versions;
- target OS, architecture and ABI;
- cryptographic checksum and signature/provenance evidence where available;
- license and notice files;
- SBOM and vulnerability review;
- packaging, update and rollback procedure.

Use platform-specific packaging and source-set conventions. Android .so, Apple .xcframework/framework artifacts, Windows .dll, and desktop .dylib/.so have different ABI, signing, sandbox and distribution requirements. Do not place all binaries into a generic src/main/resources/native directory. Do not load arbitrary downloaded libraries with System.loadLibrary or dlopen without integrity verification and an explicit trust policy.

Prefer building from audited source in a controlled pipeline. If prebuilt binaries are used, verify their provenance and hashes before packaging. Model files and voice weights are separate artifacts with their own licenses, checksums and update lifecycle.

## 6. Storage, database and vector search

SQLite is the selected authoritative persistence layer for the Stage 1 Windows Core Lite profile; Core Lite alone owns the database. FTS5 is not automatically selected. Vector search must be justified by measured retrieval requirements. For every candidate, verify exact mobile/desktop bindings, extension loading model, ABI coverage, filtering/ANN behavior, data migration, encryption boundary and maintenance burden.

Do not assume LanceDB has official supported Kotlin bindings or that sqlite-vec is production-ready on every target. Avoid a custom JNI/FFI bridge until the total maintenance and testing cost is compared with alternatives.

## 7. License and provenance records

Maintain two related but distinct records:
- docs/dependencies/dependency-ledger.csv: software libraries, plugins, native engines, runtime tools and transitive packages.
- docs/design/asset-ledger.csv: fonts, icons, images, logos, illustrations, model weights and other non-code assets.

An SBOM complements these ledgers; it does not replace manual license interpretation or provenance review. Unknown, missing or conflicting license data must be treated as unresolved, never guessed from a badge or package description.

## 8. Stage 1 deployment profile and TaskQueue isolation

Stage 1 is the owner-operated Windows local profile defined by [ADR-0010](adr/0010-stage1-authority-model.md), [ADR-0011](adr/0011-core-lite-profile.md) and [Product Topology](PRODUCT_TOPOLOGY.md):

- **Windows Desktop:** Tauri 2 + React/TypeScript UI and narrow Rust-owned OS integration.
- **Core Lite sidecar:** separate Python 3.12/FastAPI process supervised by the Desktop shell. It owns shared business rules, authorization, durable task/operation state and SQLite.
- **Android:** authenticated Bridge client; it owns only explicitly device-local data and a bounded outbox.
- **SQLite:** authoritative Stage 1 Core Lite persistence. The Desktop renderer and Android never access this database directly.

PostgreSQL and the full Mother Core are Stage 2. Redis/Valkey is not required by Stage 1 and may be considered in Stage 2 only for transient coordination; it must never be the sole durable copy of task, checkpoint, attempt or result state. The TaskQueue contract remains vendor-neutral and Core-owned.

Keep Android, Desktop frontend/Rust shell, Core Lite Python sidecar, Stage 2 server runtime and bot manifests/lockfiles/environments independently resolvable. The Core Lite sidecar is a Desktop-bundled local process, not a server-hosted Mother Core.


## 9. Profile-level packaging, SBOM and license gates

- Keep independently resolvable dependency graphs and lockfiles for the Android APK, Windows Desktop frontend/Rust shell, bundled Core Lite Python sidecar, Stage 2 Mother Core runtime and bots. Do not use one universal Python environment or one combined product manifest.
- Produce a separate SBOM and license/vulnerability report for each distributable artifact/profile: Android APK, Windows Desktop bundle (including its Core Lite sidecar), Core Lite Python environment/wheel, Stage 2 server image and bot tooling. An aggregate report may supplement, but never replace, these per-profile outputs.
- Android and Desktop frontend/Rust manifests must not import or package PostgreSQL drivers/ORMs, Redis clients, arq, pgvector or other Stage 2 server-only packages. This is enforced by `scripts/validate_architecture_contracts.py`, which scans Android Gradle, Desktop npm and Tauri Cargo manifests. The Core Lite sidecar has its own Python manifest/lockfile and may use only the Stage 1-approved local dependencies; it must not silently pull in PostgreSQL, Redis or server-only task adapters.
- A profile with no executable package manifest is not yet testable. CI must report that profile as pending/not present, not as a passed isolation test. Add the profile-specific check as soon as its first manifest is introduced.
- Review Redis/Valkey licensing by exact version and distribution method before Stage 2 adoption. Neither is required by Stage 1. External service deployment does not remove operational, network-disclosure or legal review.
- Generate and retain signed backup manifests and checksums; validate integrity and perform clean-host restore tests. Restic repository encryption does not replace backup authenticity/integrity verification.
- The Tauri Rust shell may supervise the bounded local Core Lite sidecar in Stage 1, but the renderer receives no unrestricted shell capability. Any OS helper must be scoped through Rust-owned allowlists. The Desktop shell must not start or supervise the full Stage 2 Mother Core; that runtime is deployed and supervised separately.

## 10. Contract CI gates and branch protection

- OpenAPI linting, breaking-change detection, JSON Schema validation and reproducible client generation are required contract checks for changes to API/DTO/event/task schemas.
- Schemathesis becomes a blocking runtime API test only when a real FastAPI ASGI application can be launched in CI. Until then its result is explicitly pending, not passed.
- TypeScript generation is active now. Kotlin and Rust generation/check-only jobs must be enabled before those client implementations consume a changed contract; generator choice, pinned version and output policy must be recorded first.
- Compatibility tests against released client versions become mandatory when such clients exist.
- The main ruleset requires the stable `required-ci` status context on the current live PR merge commit (`merge_commit_sha` from the Pull Requests API), not merely the source branch head or a potentially stale event-time `github.sha`. The PR Gate publishes `pending` only for the latest run/attempt for that exact PR head, validates the live source head and base, then publishes success/failure on the current merge commit and verifies that the merge ref remains stable. Superseded runs cannot publish a gate result, and a PR merged during publication must not receive a status on its landed squash commit. This publisher integration is tracked by [Issue #530](https://github.com/micronizationlab/glafira-open-source/issues/530).
