# Tauri community plugin — UNKNOWN license provenance quarantine

**Snapshot:** 2026-12-17  
**Issue:** #1125  
**Source evidence:** PR #1112, community source-cache artifact #17176520399  
**Artifact SHA-256:** `824dad975307e7c261ad2f91ed597f42eb804a4e3cfb47b9549bd556069781ae`  
**Acquisition result:** 51 plugin entries / 48 unique repositories; 39 repositories have a license-file candidate; nine have no license file in the acquired source snapshot.

## 1. Quarantined repositories

| Repository | Source snapshot finding | Adoption status |
|---|---|---|
| [getsentry/sentry-tauri](https://github.com/getsentry/sentry-tauri) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [smokingplaya/tauri-plugin-drpc](https://github.com/smokingplaya/tauri-plugin-drpc) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [HuakunShen/tauri-plugin-js](https://github.com/HuakunShen/tauri-plugin-js) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [cristofa/tauri-plugin-keep-screen-on](https://github.com/cristofa/tauri-plugin-keep-screen-on) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [HuakunShen/tauri-plugin-libsql](https://github.com/HuakunShen/tauri-plugin-libsql) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [kuyoonjo/tauri-plugin-mqtt](https://github.com/kuyoonjo/tauri-plugin-mqtt) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [kuyoonjo/tauri-plugin-tcp](https://github.com/kuyoonjo/tauri-plugin-tcp) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [fltsci/tauri-plugin-tracing](https://github.com/fltsci/tauri-plugin-tracing) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |
| [kuyoonjo/tauri-plugin-udp](https://github.com/kuyoonjo/tauri-plugin-udp) | No license file found in acquired snapshot | UNKNOWN — NOT APPROVED |

## 2. What UNKNOWN means

- The source-cache process recorded no license file candidate in the acquired repository snapshot for these nine repositories.
- This does not prove that no separate license grant exists, but no such grant is evidenced by the source-cache record.
- Package-registry metadata (for example, a crates.io or npm `license` field) has not yet been independently verified against the exact package version and source commit in this register.
- A README badge, repository topic, source header, fork, example, or neighboring package's license is not accepted as a substitute for an authoritative license grant.
- No SPDX identifier is inferred.

## 3. Required evidence before any adoption

For each repository/package, a later review must record:

1. Exact source commit and archive digest from the acquired inventory.
2. Exact published crate/NPM package name and version, if any.
3. Authoritative package metadata and its source commit/release linkage.
4. License text or explicit written grant covering the exact package/source.
5. SPDX expression only when supported by that evidence.
6. Copyright notices, attribution and NOTICE obligations.
7. Any subdirectory/monorepo licensing distinction and whether the grant covers vendored/transitive code.

If authoritative permission cannot be established, the candidate remains excluded from GLAFIRA dependencies and runtime.

## 4. Security and integration boundary

- Keep all nine candidates uninstalled and unregistered.
- Do not grant Tauri capabilities, filesystem/network access, device access, or Mother Core/Owner data access.
- Do not execute install scripts, builds, containers or binaries as part of license review.
- Preserve the source-cache artifact and its digest; do not delete or rewrite the acquisition evidence.
- This register changes no runtime dependency, lockfile, capability, permission or architecture decision.

## 5. Current disposition

**Nine repositories remain UNKNOWN / NOT APPROVED.** The 51-entry community source cache is a source acquisition result, not a legal adoption approval. The next stage is package-level provenance verification; any repository without authoritative permission remains excluded.
