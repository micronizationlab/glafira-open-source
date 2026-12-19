# Current official Tauri v2 plugin source catalog

This isolated catalog contains **only official Tauri plugin packages already used by the current GLAFIRA Mother Desktop runtime**. It is not an application package and does not add dependencies to production manifests.

## Exact direct selections

| Package | Version | Current production evidence |
|---|---:|---|
| `tauri-plugin-updater` | `2.14.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; JS wrapper declared in `apps/mother-desktop/package.json` |
| `tauri-plugin-store` | `2.5.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-window-state` | `2.5.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-notification` | `2.8.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no WebView capability granted |
| `tauri-plugin-dialog` | `2.9.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-opener` | `2.7.3` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs` |
| `tauri-plugin-single-instance` | `2.5.5` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; callback intentionally ignores argv/cwd; no WebView capability granted |
| `tauri-plugin-os` | `2.4.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no WebView OS-information capability granted |
| `tauri-plugin-positioner` | `2.4.0` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no renderer permission or tray event hook added |
| `tauri-plugin-global-shortcut` | `2.4.1` | `apps/mother-desktop/src-tauri/Cargo.toml`; registered in `src-tauri/src/main.rs`; no shortcut registration or key capture added |

The Cargo catalog resolves each selected Rust crate's exact transitive dependency graph. The npm catalog resolves the updater JavaScript wrapper's exact transitive package graph. Source archives are audit evidence only; they are not installed into the production application by this workflow.

## Production integration

The selected official Rust plugins are pinned in the production desktop manifest and registered in the native Tauri Builder. The positioner and global-shortcut plugins are present without adding renderer permissions, shortcut registration, key capture, or new capabilities. The updater JavaScript wrapper remains the only selected npm plugin.

## Verified source acquisition and delivery

Both the same-repository pull-request validation job and trusted-main evidence workflow verify the committed graph over direct HTTPS to public official Cargo/npm registries, without proxy credentials or a GitHub token. The trusted-main evidence workflow:
1. checks out the exact triggering revision;
2. consumes the committed `Cargo.lock` via `cargo fetch --locked` and `cargo vendor --locked`;
3. consumes the committed `package-lock.json` via `npm ci --ignore-scripts --no-audit --no-fund`;
4. audits exact package versions and license/provenance metadata;
5. publishes the acquired archives and inventory as a bounded-retention evidence artifact.

**The evidence artifact is not a build input.** Production builds resolve directly from official registries and verify against committed lockfiles. No build downloads or depends on the evidence artifact. Vendor trees and `node_modules` are not committed.


## Explicit exclusions

The previous 30-plugin catalogue is superseded as an acquisition input. Unused official plugins—including biometric, geolocation, NFC, barcode scanner, SQL, Stronghold, shell, filesystem and other packages—remain research-only. Community Tauri plugins, BLE/USB serial integrations, Windows App SDK and mobile-only plugins are not acquired by this task.

The inventory is evidence, not license approval or authorization to integrate further plugins.

### OSV advisory exceptions for the Tauri catalog

The catalogue lockfile has three time-limited exceptions for informational RustSec unmaintained notices only: RUSTSEC-2026-0370 (`zvariant`), RUSTSEC-2026-0371 (`zbus_names`) and RUSTSEC-2026-0372 (`zvariant_derive`). RustSec publishes no patched versions; the crates were merged into `zbus` 6.0 modules. The exceptions are scoped to this directory's Cargo.lock, expire 2027-03-19, and must be reassessed when the official Tauri dependency chain adopts the replacement. All other OSV scanning remains enabled.

The same three advisory-ID-only exceptions are mirrored in `docs/sbom/osv-scanner.toml` so OSV-Scanner applies the same expiry and justification to the generated CycloneDX inventory; no other findings are suppressed.
