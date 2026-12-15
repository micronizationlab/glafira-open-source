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

## Generated inventory status — 2026-12-15

The four generated CycloneDX 1.7 JSON files are checked in after PR #793:

| File | Components | Dependency edges | Hash coverage | License coverage |
|---|---:|---:|---:|---:|
| `core-lite.cdx.json` | 24 | 0 | 24/24 | 24/24 |
| `desktop-node.cdx.json` | 84 | 85 | 84/84 | 84/84 |
| `desktop-rust.cdx.json` | 444 | 444 | 443/444 | 444/444 after project LICENSE evidence enrichment |
| `android-gradle.cdx.json` | 225 | 0 | 164/225 | 225/225 after Maven Central POM evidence enrichment |

- Core Lite lock contains 25 entries; cdxgen omits `setuptools==80.9.0`, the build backend.
- Android Gradle lock contains 226 entries; the extra entry is the `empty` sentinel, not a package. 61 Android artifacts have no SHA-256 in the SBOM.
- Python Core and Android Gradle have no dependency edges in the generated CycloneDX documents. They are component inventories, not complete dependency graphs.
- Desktop Rust SBOM uses the verified pinned artifact with 444 packages. A later main-run baseline artifact contains 446 packages; this lock-baseline discrepancy remains open.
- The separate Windows packaging lock (13 Python entries) is not included in the four outputs.

The pipeline successfully pushes a generated branch. In the current repository configuration, the GitHub Actions token is not permitted to create pull requests, so the generated branch must be opened as a PR by an authorized actor. No workflow permission was changed.

See [the dependency vulnerability report](../security/DEPENDENCY_VULNERABILITY_REPORT_2026-12-15.md) for advisory findings and scan limitations.

## Scope and limitations

An SBOM inventories package identity and dependency information available in its source lockfiles. It does not certify license compatibility, security, provenance of every upstream artifact, or production readiness. The third-party dependency and NOTICE audit remains in progress; see [LICENSE_POLICY.md](../../LICENSE_POLICY.md).

Refresh is automated by [sbom-generate.yml](../../.github/workflows/sbom-generate.yml). The workflow pushes a generated branch; the current GitHub Actions token is not permitted to create pull requests, so an authorized actor must open the PR manually. It does not commit SBOM changes directly to `main`.
