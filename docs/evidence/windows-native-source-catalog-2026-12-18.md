# Windows-native API and desktop integration source acquisition

**Date:** 2026-12-18
**Issue:** #1132
**Scope:** six Microsoft Windows-native API, metadata and sample repositories.

## Candidate rationale

The existing Tauri plugin catalogs cover plugins, but Windows-native API projections and Win32 metadata are a separate layer. This catalog adds Rust for Windows projections, Win32 metadata source, Windows App SDK source and feature samples, classic Win32 samples, and CsWin32 as a cross-language reference only.

Microsoft's Windows App SDK documentation describes desktop APIs such as lifecycle, windowing, notifications and storage pickers; the WindowsAppSDK-Samples repository contains feature examples. The windows-rs repository provides Rust Windows API bindings, while win32metadata provides source metadata from which language projections can be generated.

## Acquisition and evidence boundary

- Resolve exact default branch and commit SHA for every repository.
- Download with a 2 GiB compressed archive cap and bounded metadata extraction.
- Validate gzip trailer/CRC through EOF and record SHA-256/size.
- Record GitHub SPDX metadata and exact license/NOTICE paths as unreviewed evidence.
- Require GLAFIRA_APPROVED_HTTPS_PROXY for manual acquisition; pull-request CI runs local tests only.
- Publish inventory metadata only. Source archive bytes remain ephemeral until exact license terms and intended redistribution are reviewed and recorded.
- Do not build, install, execute or integrate any source.

## No runtime adoption

No Tauri Builder plugin, Cargo dependency, native command, Windows capability, permission, Mother Core authority, Bridge, identity/session, database or user data is changed. Windows App SDK, Win32 samples and CsWin32 are reference candidates, not an instruction to replace the current Tauri 2/Rust host.

- Proxy transport accepts only an owner-approved http:// CONNECT endpoint without embedded credentials; TLS-to-proxy URLs fail closed because urllib does not support that transport, and NO_PROXY bypasses are cleared.
