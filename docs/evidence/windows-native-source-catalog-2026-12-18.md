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
- Keep full source archive bytes only on the ephemeral runner until job cleanup; do not publish archives or source-code excerpts. Publish inventory, selected LICENSE/NOTICE/build metadata and a bounded API symbol/path index only.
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

The trusted acquisition workflow publishes inventory, extracted LICENSE/NOTICE and build/lock metadata, plus `source-api-index.json` and `source-api-index.md` for only the two selected repositories. Full source archives remain only on the ephemeral runner and are excluded from uploaded artifacts; no source-code excerpts are published. The API index records matched Windows capability symbol names, repository-relative source paths, exact commit SHA, archive SHA-256 and scan truncation counts. It is discovery evidence, not proof that a symbol is used, safe, licensed for redistribution or integrated into GLAFIRA.

Archive bounds are 2 GiB compressed, 4 GiB decompressed and 100,000 members per repository. The source scan is separately bounded to 10,000 files, 4 MiB per file and 256 MiB total per repository. Metadata extraction remains capped at 200 license files and 400 manifest/readme files per repository; each source record includes candidate counts and explicit truncation flags. Root and first-level manifests are prioritized before deep vendored notices. A trusted main-push or manual-main acquisition is complete only when `analysis_complete=true` in `source-api-index.json`; inspect per-repository `metadata_truncated`, `source_scan_truncated` and capability `paths_truncated` flags. Any failed acquisition or truncation leaves the evidence partial.


## Workflow execution correction

The first post-merge push did not start any jobs, so no source archive was downloaded. The workflow now separates PR-only tests from main-only push/manual acquisition, uses `ubuntu-latest`, checks out `refs/heads/main` and removes the `pull_request_target` acquisition path. The proxy secret is scoped only to the trusted-main acquisition job.


## Trusted-main scheduling guard correction

The first push after PR #1232 created a workflow run but GitHub reported zero jobs. No source acquisition occurred. The acquisition job now uses the direct condition `github.ref == 'refs/heads/main' && github.event_name != 'pull_request'`; the workflow trigger itself is limited to main push and manual dispatch, while PR events schedule only the secret-free test job. This is a scheduling correction, not evidence that either archive has been downloaded.
