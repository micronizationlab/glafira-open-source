# Windows Desktop capability and source-acquisition coverage — 2026-12-18

**Status:** evidence map; not a production-completeness claim.
**Base:** main at `3dc25f18796a1b1a9ccc9cc3cf5be76f6679aeca`.
**Purpose:** distinguish Windows capabilities already present in GLAFIRA Desktop from missing functionality and from source-catalog candidates that have not yet been acquired.
**Boundary:** Windows Desktop / Stage 1 only. No Micronization, Token, Kadrovik or other subproject implementation is included. No Windows SDK, Windows App SDK, WinUI, .NET or additional runtime dependency is approved by this document.

## 1. Existing Windows implementation evidence

The current Desktop package is Tauri 2.13.1 / Rust edition 2021 / MSRV 1.94. Its manifest pins the existing native and Tauri integrations; the lockfile contains the Tauri plugin versions shown below. The Windows target currently uses `windows-sys` 0.61.2 (the manifest's exact pin) and `rfd` 0.15.4. The lockfile may contain additional historical/transitive versions of windows-sys; use the target-specific dependency graph, not the first lockfile match, when preparing an SBOM.

| Capability | Existing implementation | Evidence / limitation |
|---|---|---|
| Desktop shell and WebView | Tauri 2 + React/TypeScript; one main window, 1280×820 with minimum 900×620 | `tauri.conf.json`; current app uses Tauri's WebView model, not WinUI/Windows App SDK. |
| Window geometry | `tauri-plugin-window-state` 2.5.1 is a direct dependency and registered in Builder with POSITION, SIZE and MAXIMIZED flags | Existing reuse; do not add another window-state library. Verify restore behavior on clean profile, multi-monitor/DPI changes and corrupted state before declaring the UX complete. |
| Native tray | Tauri tray icon and menu with Open and Quit actions | `main.rs`; no separate tray framework needed. |
| UI preferences | `tauri-plugin-store` 2.5.1; application code persists only an allowlisted active-page identifier | `ui_preferences.rs`; this is not a general secure secret store. |
| Signed updates | `tauri-plugin-updater` 2.14.1 registered; config requires signed versions and declares a release manifest endpoint | Updater configuration is present. End-to-end signing, key custody, staged rollout, rollback and recovery still require exact release-pipeline evidence. |
| Update transaction | GLAFIRA-owned update transaction state machine verifies a pre-update checkpoint and candidate, stages/starts/health-checks, commits active generation and rolls back on failure | `update_transaction.rs` is a transaction abstraction with tests; do not equate it with proof that the production Windows updater backend is fully wired. |
| Protected local recovery state | Windows DPAPI `CryptProtectData` / `CryptUnprotectData`; protected in-memory data uses `CryptProtectMemory` | `main.rs`; used for Owner recovery/session material. This does not prove a generic Windows Credential Manager, CNG, TPM or enterprise vault integration. |
| Core Lite process lifecycle | Windows Job Object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, assignment of the child process, and explicit termination path | `core_supervisor.rs`; existing process supervision, not a general-purpose worker sandbox. |
| Native file selection | `rfd` 0.15.4 opens native file dialogs for Bridge TLS certificate/private-key selection | File selection exists for this narrow settings flow; it is not a full file manager or unrestricted filesystem API. |
| Bridge TLS configuration | Desktop forwards only explicitly named Bridge environment settings to Core Lite; Core validates the listener configuration | Existing Bridge supervisor path. It does not authorize automatic LAN exposure or arbitrary inherited environment variables. |
| Installer formats | Tauri bundle targets NSIS and MSI | `tauri.conf.json`; installer generation alone does not establish signing, upgrade-in-place, uninstall cleanup or WebView2 bootstrap acceptance. |

## 2. Current Windows-native source catalogue

The catalogue lists six upstream repositories:

1. `microsoft/windows-rs` — Rust Windows API projections.
2. `microsoft/win32metadata` — Win32 API metadata.
3. `microsoft/WindowsAppSDK` — modern Windows desktop APIs.
4. `microsoft/WindowsAppSDK-Samples` — API feature samples.
5. `microsoft/Windows-classic-samples` — classic Win32 examples.
6. `microsoft/CsWin32` — C# interop source generator, reference only.

These are discovery candidates, not approved dependencies. The existing app already uses `windows-sys`; `windows-rs` must be compared API-by-API and footprint-by-footprint, not added wholesale. Win32 metadata is source-generation input, not a runtime dependency. Windows App SDK may add packaging/runtime requirements and does not automatically fit the current Tauri/WebView process. Classic samples require per-sample license and age review. CsWin32 is not a Rust runtime library.

**Acquisition state on this evidence date:** no source archive digest or completed metadata inventory is recorded for these six repositories. The workflow's PR Gate validates acquisition code; it does not prove that upstream source archives were downloaded, license notices were fully extracted, or nested dependencies were reviewed.

## 3. Windows workflow defect requiring separate resolution

The post-merge Windows-native acquisition workflow is intended to run after a trusted merge or a trusted manual dispatch, use the owner-approved proxy, pin upstream commits, bound archive/metadata processing and publish metadata-only artifacts.

The main-branch push associated with commit `3dc25f18796a1b1a9ccc9cc3cf5be76f6679aeca` produced a Windows-native source-catalog Actions run (`50276155469`) with conclusion `failure` and **zero jobs** (`total_count: 0`). Three other source/baseline workflows triggered by the same push also reported failure with zero jobs. This is not a source-download failure: no acquisition job ran, so no archive, proxy or license-extraction conclusion can be drawn.

PR #1217 changes checkout from the moving `refs/heads/main` reference to the immutable `pull_request.merge_commit_sha` (or `github.sha` for trusted main push/manual dispatch). Its exact-head Soft CI, DCO and PR Gate passed at the time of this record. That change fixes revision pinning, but it does **not by itself explain or prove resolution of the zero-job workflow runs**. Do not mark Windows acquisition operational until a trusted post-merge/manual run has at least one executed acquisition job, a successful conclusion and the expected inventory/metadata artifacts.

The proxy secret must remain a secret; never echo it, put it in workflow logs, or copy it into this evidence file.

## 4. Functional gaps to close or verify before selecting more Windows sources

| Area | Status | Next proof / decision |
|---|---|---|
| Window-state restoration | Existing plugin registered | Test restore across restart, monitor topology changes, DPI scaling, minimized/maximized state and malformed state file. Only add code if a reproducible gap remains. |
| Tray and lifecycle | Open/Quit menu exists | Test close-to-tray vs quit semantics, shutdown ordering, duplicate-instance behavior, app restart and orphan Core prevention. Do not assume close-to-tray is already implemented. |
| DPAPI recovery state | Existing direct API use | Verify CurrentUser scope, ACLs, file replacement atomicity, profile migration, backup/restore behavior and recovery after Windows user-profile loss. Evaluate Credential Manager/CNG only for a demonstrated missing use case. |
| Process supervision | Job Object kill-on-close exists | Test child crash, parent crash, forced termination, Windows restart, nested job constraints and bounded shutdown. Job Object is not an isolation sandbox. |
| Updates | Tauri updater and GLAFIRA update transaction exist | Prove release signing key custody, signature rejection, version rollback protection, interrupted install, rollback to previous generation, backup preservation and NSIS/MSI upgrade/uninstall behavior. |
| Installer/runtime prerequisites | NSIS and MSI targets configured | Verify clean Windows 10/11 installation, WebView2 runtime behavior, non-admin install, upgrade, repair, uninstall and retained user data. |
| Notifications | No notification plugin/API use found in the reviewed Desktop entrypoint | Decide whether Windows notifications are an actual Stage 1 requirement. If yes, compare the official Tauri notification plugin and native Windows API; do not import a second notification stack before that proof. |
| Startup integration | No autostart plugin/API use found in the reviewed manifest/entrypoint | Keep off by default. Add only after explicit owner-facing opt-in and uninstall/disable semantics are specified. |
| Secure vault beyond DPAPI | No Credential Manager/CNG/TPM integration identified in the reviewed path | Do not download a vault framework speculatively. First list each secret, its lifecycle, required roaming/recovery properties and threat model. |
| Diagnostics and crash support | No dedicated Windows diagnostics bundle evidenced by this review | Define privacy-safe, redacted local diagnostics and crash-recovery acceptance before selecting a library. |
| Windows API surface | Existing narrow `windows-sys` feature set | Build an API-to-feature map from actual code and uncovered requirements; acquire only upstream modules needed to close measured gaps. |

## 5. Download and integration decision rules

1. First finish the six-repository source acquisition and publish exact upstream commit SHA, archive SHA-256/size, root and nested LICENSE/NOTICE evidence, manifest/lockfile metadata and explicit truncation flags.
2. If metadata is truncated, the affected repository is not license/dependency-complete. Schedule a bounded follow-up acquisition or a more targeted upstream path scan.
3. Compare candidate APIs with existing `windows-sys`, Tauri plugins and GLAFIRA-owned code. Reuse the existing window-state, updater, store, tray, DPAPI, Job Object and `rfd` paths where they meet requirements.
4. Add `windows-rs`, Windows App SDK, CsWin32 or another native component only when a named required function is missing and a minimal isolated proof demonstrates a clear advantage.
5. For every adopted component, pin exact version/revision, record direct/transitive licenses and notices, security posture, Windows versions/architectures, package footprint, data access and removal path; update the dependency ledger and lockfiles in the same one-task implementation PR.
6. Do not mix Windows Desktop integration with subproject blocks. The current scope excludes Token, Micronization, Kadrovik and other subproject-specific runtime integrations; shared platform foundations may still be reused by the main GLAFIRA product.

## 6. Immediate independent work items

- Resolve and rerun the zero-job Windows acquisition workflow; inspect all four zero-job workflows from the same push as a shared Actions-trigger/configuration issue.
- Complete Windows source acquisition with immutable SHA and metadata artifacts; verify actual output before expanding the download list.
- Execute Windows acceptance tests for window state, tray/process lifecycle, DPAPI recovery and update rollback.
- Produce a measured gap list; only then select additional Windows upstream sources or implement missing native functions.

## 7. Non-claims

This evidence map does not claim Windows Desktop is production-complete, that all six Microsoft repositories have been downloaded, that the proxy has been exercised successfully, that the updater's protected release key has been verified, or that notifications/autostart/enterprise vault features are implemented. It does not select a new Windows API binding family or change the Stage 1 architecture.
