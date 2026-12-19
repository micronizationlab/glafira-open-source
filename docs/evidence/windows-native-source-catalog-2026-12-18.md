# Windows-native API and desktop integration source acquisition

**Date:** 2026-12-18
**Issue:** #1132
**Acquisition scope:** exactly two selected Microsoft repositories: `microsoft/windows-rs` and `microsoft/win32metadata`.

## Candidate rationale

The existing Tauri plugin catalogs cover plugins, but Windows-native API projections and Win32 metadata are a separate layer. This acquisition includes only Rust for Windows projections (`microsoft/windows-rs`) and Win32 metadata (`microsoft/win32metadata`). Windows App SDK, its Samples, Windows Classic Samples and CsWin32 remain deferred and are not downloaded.

Microsoft's Windows App SDK documentation describes desktop APIs such as lifecycle, windowing, notifications and storage pickers; the WindowsAppSDK-Samples repository contains feature examples. The windows-rs repository provides Rust Windows API bindings, while win32metadata provides source metadata from which language projections can be generated.

## Acquisition and evidence boundary

- Resolve exact default branch and commit SHA for the two selected repositories only.
- Download only the two selected archives with a 2 GiB compressed archive cap and bounded metadata extraction.
- Validate gzip trailer/CRC through EOF and record SHA-256/size.
- Record GitHub SPDX metadata and exact license/NOTICE paths as unreviewed evidence.
- Require GLAFIRA_APPROVED_HTTPS_PROXY for manual acquisition; pull-request CI runs local tests only.
- Retain the exact five selected source archives (four pinned windows-sys crate versions and one pinned win32metadata snapshot) in a 90-day GitHub Actions artifact after verifying their SHA-256 values against inventory.json. Do not commit archive bytes into Git or publish source-code excerpts. The same artifact contains inventory, selected LICENSE/NOTICE/build metadata and the bounded API symbol/path index.
- Do not build, install, execute or integrate any source.

## No runtime adoption

No Tauri Builder plugin, Cargo dependency, native command, Windows capability, permission, Mother Core authority, Bridge, identity/session, database or user data is changed. Windows App SDK, Win32 samples and CsWin32 are reference candidates, not an instruction to replace the current Tauri 2/Rust host.

- Proxy transport accepts only an owner-approved http:// CONNECT endpoint without embedded credentials; TLS-to-proxy URLs fail closed because urllib does not support that transport, and NO_PROXY bypasses are cleared.

## Current GLAFIRA Desktop compatibility screen (verified 2026-12-18)

The current mainline Desktop host uses Tauri 2.13.1, Rust edition 2021/MSRV 1.94, `windows-sys 0.61.2` with narrowly selected Foundation, Security/Cryptography, JobObjects, Threading, Memory and FileSystem features, and `rfd 0.15.4`. Existing Rust commands already use Windows DPAPI and Job Object-adjacent native APIs; these are not blank-slate replacement candidates.

Candidate fit:
- `microsoft/windows-rs`: alternative/projection family to compare with the already integrated `windows-sys`; do not add both wholesale. Compare only missing APIs and generated binding footprint.
- `microsoft/win32metadata`: source metadata/tooling input, not a runtime library.
- `microsoft/WindowsAppSDK` and `WindowsAppSDK-Samples`: native desktop API/reference candidates; they do not automatically fit the current Tauri/WebView process model and may introduce packaging/runtime prerequisites.
- `Windows-classic-samples`: reference only; sample-specific age, license and build requirements must be checked individually.
- `CsWin32`: C# source generator, not a Rust runtime dependency; reference only unless a separately justified .NET component is approved.

The compatibility matrix is recorded against current mainline (Tauri 2.13.1 / MSRV 1.94). No candidate is currently integrated from this catalog.

No source acquisition artifact or source digest is yet recorded for the two selected repositories. The workflow now supports a trusted push to main after merge (as well as manual dispatch); the owner-approved proxy secret is required for either trusted acquisition run. The workflow requires the owner-approved proxy secret; source bytes, exact license/NOTICE texts and nested dependency evidence remain NOT_VERIFIED until that trusted workflow run completes. PR Gate tests the acquisition code only and does not prove source download completion.


## Metadata and source API index bundle

The trusted acquisition workflow publishes inventory, extracted LICENSE/NOTICE and build/lock metadata, plus `source-api-index.json` and `source-api-index.md` for only the two selected repositories. The exact five selected source archives are included in a 90-day Actions artifact after checksum verification; archive bytes are not committed to Git and no source-code excerpts are published. The API index records matched Windows capability symbol names, repository-relative source paths, exact commit SHA, archive SHA-256 and scan truncation counts. It is discovery evidence, not proof that a symbol is used, safe, licensed for redistribution or integrated into GLAFIRA.

Archive bounds are 2 GiB compressed, 4 GiB decompressed and 100,000 members per repository. The source scan is separately bounded to 10,000 files, 4 MiB per file and 256 MiB total per repository. Metadata extraction remains capped at 200 license files and 400 manifest/readme files per repository; each source record includes candidate counts and explicit truncation flags. Root and first-level manifests are prioritized before deep vendored notices. A trusted main-push or manual-main acquisition is complete only when `analysis_complete=true` in `source-api-index.json`; inspect per-repository `metadata_truncated`, `source_scan_truncated` and capability `paths_truncated` flags. Any failed acquisition or truncation leaves the evidence partial.


## Workflow execution correction

The first post-merge push did not start any jobs, so no source archive was downloaded. The workflow now separates PR-only tests from main-only push/manual acquisition, uses `ubuntu-latest`, checks out `refs/heads/main` and removes the `pull_request_target` acquisition path. The proxy secret is scoped only to the trusted-main acquisition job.


## Exact Windows source archive selection

The Windows dependency graph contains four `windows-sys` versions used by Windows-target consumers. The acquisition set is exactly these four published crate archives plus one Win32Metadata release:

| Archive | Windows-target consumer(s) | Cargo.lock SHA-256 |
|---|---|---|
| `windows-sys 0.52.0` | `ring 0.17.14` | `282be5f36a8ce781fad8c8ae18fa3f9beff57ec1b52cb3de0789201425d9a33d` |
| `windows-sys 0.59.0` | `rfd 0.15.4` | `1e38bc4d79ed67fd075bcc251a1c39b32a1776bbe92e5bef1f0bf1f8c531853b` |
| `windows-sys 0.61.2` | GLAFIRA Mother Desktop and multiple Windows-target dependencies | `ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc` |
| `windows-sys 0.101.0` | `dirs-sys 0.5.0` | `eed2df9f5f458664c87437f6758f0d93085b06433bf66b2b84c23c19f3d2012c` |
| `microsoft/win32metadata v71.0.52-preview` | Win32 API metadata reference | commit `91b85c95305645db8495f88c016dde0a1f324aab` |

`windows-sys 0.45.0` is intentionally excluded: its only lockfile consumer is `jni 0.21.1`, and Tauri 2.13.1 declares `jni` only for `cfg(target_os = "android")`. The Windows App SDK, sample repositories and CsWin32 remain deferred. No additional Windows archive is selected.

The four crate archives are downloaded directly from static.crates.io through the approved proxy and checked against the exact Cargo.lock SHA-256 values. Their Cargo.toml license expressions and LICENSE/NOTICE files are extracted as unreviewed evidence. Win32Metadata is downloaded by verified tag commit SHA. The API symbol index identifies each archive separately by source ID and version.

The archive SHA-256 values will be re-confirmed in the acquisition inventory after the trusted-main workflow completes. No archive is claimed acquired yet.
