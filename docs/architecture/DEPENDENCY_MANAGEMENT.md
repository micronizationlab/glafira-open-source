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

If Kotlin Multiplatform or Compose is selected, use Gradle Version Catalogs (gradle/libs.versions.toml) for centralized plugin and library aliases. Also commit the Gradle Wrapper, wrapper distribution checksum, dependency lockfiles, and Gradle dependency-verification metadata.

Do not create a catalog containing speculative versions. Populate it only after the corresponding framework/dependency ADR is accepted and the exact artifacts are confirmed in the official repositories.

CI must use dependency locking and verification. Review plugin portal dependencies separately from Maven dependencies. Use platform source sets and explicit target declarations; do not assume an Android-compatible artifact is automatically valid for iOS or desktop.

## 4. Web / Tauri

If a web or Tauri surface is selected, choose one package manager and commit its lockfile (pnpm-lock.yaml for pnpm or package-lock.json for npm). CI must use frozen/clean installation. Pin Node.js and package-manager versions. Keep build-time tooling distinct from runtime dependencies and audit transitive packages.

Do not introduce Radix UI, Tailwind, React, or Tauri until the relevant desktop/UI ADR is accepted.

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

SQLite + FTS5 is a possible MVP baseline to evaluate, not an approved database decision. Vector search must be justified by measured retrieval requirements. For every candidate, verify the exact mobile/desktop bindings, extension loading model, ABI coverage, filtering/ANN behavior, data migration, encryption boundary and maintenance burden.

Do not assume LanceDB has official supported Kotlin bindings or that sqlite-vec is production-ready on every target. Avoid a custom JNI/FFI bridge until the total maintenance and testing cost is compared with alternatives.

## 7. License and provenance records

Maintain two related but distinct records:
- docs/dependencies/dependency-ledger.csv: software libraries, plugins, native engines, runtime tools and transitive packages.
- docs/design/asset-ledger.csv: fonts, icons, images, logos, illustrations, model weights and other non-code assets.

An SBOM complements these ledgers; it does not replace manual license interpretation or provenance review. Unknown, missing or conflicting license data must be treated as unresolved, never guessed from a badge or package description.

## 8. Stage 1 deployment profile and TaskQueue isolation

Stage 1 server Mother uses the Python 3.12/FastAPI server runtime with PostgreSQL as authoritative persistence. Redis, if retained under the accepted ADR-0001 baseline, is transient coordination only; it is never the durable source of task truth. The server task queue is defined by the Task Queue Contract. Android and Server Desktop are clients and must not package server database drivers, Redis clients, arq or the authoritative task scheduler.

Do not treat the former Mother Local/Mother LAN SQLite queue profiles as Stage 1 deployment profiles. A future standalone local node would require a separate owner-approved topology decision. Keep Android, Server Desktop, server runtime and bot manifests/lockfiles/environments independently resolvable.


## 9. Profile-level packaging, SBOM and license gates

- Keep independently resolvable dependency graphs and lockfiles for Android Client, Server Desktop, Server Mother runtime and Bots. A future standalone local node is excluded until separately approved. Do not use one universal Python environment or one combined product manifest.
- Produce a separate SBOM and license/vulnerability report for each distributable artifact/profile: Android APK, Server Desktop bundle, Server image and bot tooling. An aggregate report may supplement, but never replace, these per-profile outputs.
- Android and Server Desktop architecture CI must fail if their manifests import or install PostgreSQL drivers/ORMs, Redis clients, arq, pgvector or other server-only packages. This is enforced by `scripts/validate_architecture_contracts.py`, which scans the Android Gradle manifest, Server Desktop npm manifest and Tauri Cargo manifest; missing client manifests fail closed. The validator runs in the existing required PR Gate and has regression tests in `scripts/tests/test_validate_architecture_contracts.py`. Android packaging must not include Python server dependencies. Server image checks must not silently absorb desktop/client dependencies.
- A profile with no executable package manifest is not yet testable. CI must report that profile as pending/not present, not as a passed isolation test. Add the profile-specific check as soon as its first manifest is introduced.
- Review Redis licensing by exact version and distribution method before adoption. Valkey is a candidate alternative, not a pre-approved dependency. External service deployment does not remove operational, network-disclosure or legal review.
- Generate and retain signed backup manifests and checksums; validate integrity and perform clean-host restore tests. Restic repository encryption does not replace backup authenticity/integrity verification.
- Server Desktop receives no unrestricted shell capability. Any explicitly approved client-side OS helper must be separately scoped through Rust-owned allowlists; it must not start, host or supervise the server Mother Core. The server runtime lifecycle is owned by the server deployment supervisor.

## 10. Contract CI gates and branch protection

- OpenAPI linting, breaking-change detection, JSON Schema validation and reproducible client generation are required contract checks for changes to API/DTO/event/task schemas.
- Schemathesis becomes a blocking runtime API test only when a real FastAPI ASGI application can be launched in CI. Until then its result is explicitly pending, not passed.
- TypeScript generation is active now. Kotlin and Rust generation/check-only jobs must be enabled before those client implementations consume a changed contract; generator choice, pinned version and output policy must be recorded first.
- Compatibility tests against released client versions become mandatory when such clients exist.
- A workflow being present or passing does not by itself make it a GitHub required status check. Repository ruleset administration must explicitly require the stable check names; until then, report this as a governance action still outstanding.
