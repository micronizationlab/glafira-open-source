# Windows-native API and desktop integration source catalog

This source-only catalog extends discovery beyond the Tauri official/community plugin lists and the existing 54-repository cross-stage portfolio.

Candidates:
- Rust for Windows API projections.
- Win32 metadata source.
- Windows App SDK source.
- Windows App SDK feature samples.
- Classic Win32 desktop samples.
- CsWin32 as a cross-language API reference only.

## Acquisition

Trusted push to main after merge, or manual workflow dispatch, resolves exact default-branch commit SHAs through the owner-approved HTTPS proxy, downloads bounded codeload archives, validates gzip integrity, records SHA-256/size and extracts bounded root/first-level license/notice and build metadata. Pull-request CI runs local tests only. The only acquired source archives are `microsoft/windows-rs` and `microsoft/win32metadata`. `microsoft/WindowsAppSDK`, `microsoft/WindowsAppSDK-Samples`, `microsoft/Windows-classic-samples` and `microsoft/CsWin32` remain recorded as deferred candidates and are not downloaded. The exact five selected source archives (four pinned windows-sys crate versions and one pinned win32metadata snapshot) are SHA-256 verified against inventory.json and uploaded with the inventory, metadata and API index as a GitHub Actions artifact retained for 90 days. Archive bytes are not committed to the Git repository, and no source-code excerpts are uploaded. The workflow publishes inventory, selected LICENSE/NOTICE/build metadata and a bounded Windows API symbol/path index (`source-api-index.json` and `.md`). The index records matched API symbol names, repository-relative paths, exact source commit and archive digest, and explicit scan truncation state. It is discovery evidence only, not proof of runtime behavior, license approval or GLAFIRA integration.

Resource bounds: 2 GiB compressed archive, 4 GiB decompressed stream, 100,000 TAR members, 10,000 source files, 4 MiB per source file and 256 MiB source scan per repository. Metadata extraction remains separately bounded to 200 license files and 400 manifest/readme files.

No package manager, build script, sample, binary or downloaded source is executed. A GitHub SPDX value or a LICENSE path is evidence, not approval.

## Integration boundary

No Tauri Builder plugin, Cargo dependency, Windows capability, native command, permission, Mother Core authority, Bridge, identity/session, database or user data is changed. Candidate selection and platform compatibility are deferred to the later technical audit.
