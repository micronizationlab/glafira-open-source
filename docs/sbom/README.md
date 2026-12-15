# CycloneDX SBOMs

This directory contains lockfile-derived CycloneDX JSON inventories for the GLAFIRA Stage 1 application packages.

## Generator selection

Use **OWASP cdxgen** as the single generator. It reads the lockfile formats present here:
- Python: pip requirements lock format (`requirements.lock`, staged as `requirements.txt` for the Python extractor).
- Node.js: `package-lock.json`.
- Rust: `Cargo.lock`.
- Kotlin/Gradle: `gradle.lockfile`; use `--feature-flags gradle-prefer-lockfile` so cdxgen reads the committed lockfile instead of resolving a fresh graph.

Why cdxgen rather than sbomify-action: cdxgen is the single CLI requested for a single-tool pipeline and directly supports all four lockfile formats. sbomify-action is an orchestration layer that selects several ecosystem-specific generators (including cdxgen), so it is convenient as an action but is not one generator. The separate CycloneDX Gradle plugin is unnecessary because cdxgen can read Gradle lockfiles directly. Sources: [cdxgen lockfile and Gradle options](https://github.com/cdxgen/cdxgen), [sbomify generator routing](https://sbomify.com/sbomify-action/sources/).

## Outputs

The generation workflow writes four files because Desktop has two independently locked ecosystems:
- `core-lite.cdx.json` — Python Core Lite.
- `desktop-node.cdx.json` — Tauri Desktop frontend (Node.js).
- `desktop-rust.cdx.json` — Tauri Desktop native host (Rust).
- `android-gradle.cdx.json` — Android/Kotlin Gradle dependencies.

The workflow disables dependency installation/resolution. SBOMs are generated from lockfiles only; the Android scan explicitly prefers the Gradle lockfile. No generator or scanner is added to application runtime dependencies.

## Desktop lockfile provenance

The current `main` tree does not yet contain `package-lock.json` or `Cargo.lock`. The generation job therefore retrieves the immutable Desktop lock-baseline artifact from GitHub Actions run `49234945050`, artifact `16726661291`, and verifies its published SHA-256 digest and source run SHA before scanning. That artifact was generated from commit `3bb3fb677e8ff59083763b6568138a54adc05491`; the Desktop `package.json` and `Cargo.toml` at that source commit were verified identical to the current `main` manifests. The baseline workflows and their triggers are not modified by this SBOM pipeline.

SBOM files are generated from the checked-in Python and Android locks plus this verified Desktop artifact. If the Desktop lock-baseline artifact expires or its source identity/digest no longer matches, generation stops rather than silently scanning manifests or inventing resolved versions.

## Scope and limitations

An SBOM inventories package identity and dependency information available in its source lockfiles. It does not certify license compatibility, security, provenance of every upstream artifact, or production readiness. The third-party dependency and NOTICE audit remains in progress; see [LICENSE_POLICY.md](../../LICENSE_POLICY.md).

Refresh is automated by [sbom-generate.yml](../../.github/workflows/sbom-generate.yml). The workflow opens a separate PR containing generated JSON; it does not commit SBOM changes directly to `main`.
