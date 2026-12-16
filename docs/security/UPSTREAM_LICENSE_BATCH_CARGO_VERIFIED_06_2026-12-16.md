# Version-pinned upstream Cargo license evidence — batch 06

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Nine previously unconfirmed Cargo PURLs are bound to actual upstream license files. For packages with docs.rs VCS metadata, the exact version's `.cargo_vcs_info.json` supplies the immutable source commit and package path. For workspace members without separate docs.rs VCS metadata, the exact member `Cargo.toml` was fetched from the same commit as the parent package and checked for the version and license expression; these are explicitly marked as shared-commit cross-checks, not independent package-level VCS proofs.

The evidence register links directly to the real upstream license files. The local path field is blank because no SPDX template or synthesized local text is substituted. Original SBOM expressions are preserved.

## Verified components

### `pkg:cargo/syn@2.0.119`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/dtolnay/syn/3295f9e9841785ac88a5e558c884854d5fb7d67f/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/syn/2.0.119/source/.cargo_vcs_info.json), commit `3295f9e9841785ac88a5e558c884854d5fb7d67f`
- Actual upstream license file(s): [LICENSE-APACHE](https://raw.githubusercontent.com/dtolnay/syn/3295f9e9841785ac88a5e558c884854d5fb7d67f/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/dtolnay/syn/3295f9e9841785ac88a5e558c884854d5fb7d67f/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/syn@3.0.10`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/dtolnay/syn/97ec37dda8a893a460066da694fd1eb7cb30538a/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/syn/3.0.10/source/.cargo_vcs_info.json), commit `97ec37dda8a893a460066da694fd1eb7cb30538a`
- Actual upstream license file(s): [LICENSE-APACHE](https://raw.githubusercontent.com/dtolnay/syn/97ec37dda8a893a460066da694fd1eb7cb30538a/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/dtolnay/syn/97ec37dda8a893a460066da694fd1eb7cb30538a/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/webview2-com@0.39.1`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/wravery/webview2-rs/edc2caf886175ccaebe86078c9cfe1ae2a187328/crates/webview2-com/Cargo.toml)
- Workspace manifest: [Cargo.toml](https://raw.githubusercontent.com/wravery/webview2-rs/edc2caf886175ccaebe86078c9cfe1ae2a187328/Cargo.toml), which declares version `0.39.1` and license `MIT`.
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/webview2-com/0.39.1/source/.cargo_vcs_info.json), commit `edc2caf886175ccaebe86078c9cfe1ae2a187328`, path `crates/webview2-com`
- Actual upstream license file(s): [../../LICENSE](https://raw.githubusercontent.com/wravery/webview2-rs/edc2caf886175ccaebe86078c9cfe1ae2a187328/LICENSE)
- Manifest and SBOM expression retained: `MIT`

### `pkg:cargo/webview2-com-sys@0.39.1`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/wravery/webview2-rs/edc2caf886175ccaebe86078c9cfe1ae2a187328/crates/bindings/Cargo.toml)
- Workspace manifest: [Cargo.toml](https://raw.githubusercontent.com/wravery/webview2-rs/edc2caf886175ccaebe86078c9cfe1ae2a187328/Cargo.toml), which declares version `0.39.1` and license `MIT`.
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/webview2-com-sys/0.39.1/source/.cargo_vcs_info.json), commit `edc2caf886175ccaebe86078c9cfe1ae2a187328`, path `crates/bindings`
- Actual upstream license file(s): [../../LICENSE](https://raw.githubusercontent.com/wravery/webview2-rs/edc2caf886175ccaebe86078c9cfe1ae2a187328/LICENSE)
- Manifest and SBOM expression retained: `MIT`

### `pkg:cargo/webview2-com-macros@0.8.1`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/wravery/webview2-rs/dffa41a8a46d3f5565eefbff2de57d38d399f158/crates/callback-macros/Cargo.toml)
- Workspace manifest: [Cargo.toml](https://raw.githubusercontent.com/wravery/webview2-rs/dffa41a8a46d3f5565eefbff2de57d38d399f158/Cargo.toml), which declares version `0.8.1` and license `MIT`.
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/webview2-com-macros/0.8.1/source/.cargo_vcs_info.json), commit `dffa41a8a46d3f5565eefbff2de57d38d399f158`, path `crates/callback-macros`
- Actual upstream license file(s): [../../LICENSE](https://raw.githubusercontent.com/wravery/webview2-rs/dffa41a8a46d3f5565eefbff2de57d38d399f158/LICENSE)
- Manifest and SBOM expression retained: `MIT`

### `pkg:cargo/serialize-to-javascript@0.1.2`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/chippers/serialize-to-javascript/5401db83de0d561231605bf658c2f468dbe7ffd1/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/serialize-to-javascript/0.1.2/source/.cargo_vcs_info.json), commit `5401db83de0d561231605bf658c2f468dbe7ffd1`
- Actual upstream license file(s): [LICENSE-APACHE](https://raw.githubusercontent.com/chippers/serialize-to-javascript/5401db83de0d561231605bf658c2f468dbe7ffd1/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/chippers/serialize-to-javascript/5401db83de0d561231605bf658c2f468dbe7ffd1/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/serialize-to-javascript-impl@0.1.2`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/chippers/serialize-to-javascript/5401db83de0d561231605bf658c2f468dbe7ffd1/impl/Cargo.toml)
- Actual upstream license file(s): [LICENSE-APACHE](https://raw.githubusercontent.com/chippers/serialize-to-javascript/5401db83de0d561231605bf658c2f468dbe7ffd1/impl/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/chippers/serialize-to-javascript/5401db83de0d561231605bf658c2f468dbe7ffd1/impl/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/x11@2.21.0`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/AltF02/x11-rs/fced94ef6eb5935c892079a46812806f7b7a9237/x11/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/x11/2.21.0/source/.cargo_vcs_info.json), commit `fced94ef6eb5935c892079a46812806f7b7a9237`, path `x11`
- Actual upstream license file(s): [LICENSE-MIT](https://raw.githubusercontent.com/AltF02/x11-rs/fced94ef6eb5935c892079a46812806f7b7a9237/x11/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT`

### `pkg:cargo/x11-dl@2.21.0`
- Exact package manifest: [Cargo.toml](https://raw.githubusercontent.com/AltF02/x11-rs/fced94ef6eb5935c892079a46812806f7b7a9237/x11-dl/Cargo.toml)
- Actual upstream license file(s): [LICENSE-MIT](https://raw.githubusercontent.com/AltF02/x11-rs/fced94ef6eb5935c892079a46812806f7b7a9237/x11-dl/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT`

## Exclusions

No other unverified package is changed in this batch. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
