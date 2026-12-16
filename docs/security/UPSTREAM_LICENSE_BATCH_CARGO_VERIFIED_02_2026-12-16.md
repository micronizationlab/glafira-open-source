# Version-pinned upstream Cargo license evidence — batch 02

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Nine previously unconfirmed Cargo PURLs are bound to actual upstream license files at immutable source commits. For crates.io packages, the commit was read from the exact-version crate's embedded `.cargo_vcs_info.json`; exact package manifests and license texts were then fetched from those commits. For workspace crates, the package manifest and root workspace license declaration were both checked where the package inherits `license.workspace`.

The evidence register links directly to the real upstream license files, not generic SPDX templates. The original SBOM license expression is preserved exactly for every PURL. The path column is intentionally blank because the text is linked at its upstream source and no locally synthesized replacement is used.

## Verified PURLs

### `pkg:cargo/cargo-platform@0.3.3`
- Package manifest: [crates/cargo-platform/Cargo.toml](https://raw.githubusercontent.com/rust-lang/cargo/f2d3ce0bd7f24a49f8f72d9000448f8838c4e850/crates/cargo-platform/Cargo.toml)
- Workspace license declaration: [Cargo.toml](https://raw.githubusercontent.com/rust-lang/cargo/f2d3ce0bd7f24a49f8f72d9000448f8838c4e850/Cargo.toml), `MIT OR Apache-2.0`
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/cargo-platform/0.3.3/source/.cargo_vcs_info.json), commit `f2d3ce0bd7f24a49f8f72d9000448f8838c4e850`, path `crates/cargo-platform`
- Actual texts: [LICENSE-APACHE](https://raw.githubusercontent.com/rust-lang/cargo/f2d3ce0bd7f24a49f8f72d9000448f8838c4e850/crates/cargo-platform/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/rust-lang/cargo/f2d3ce0bd7f24a49f8f72d9000448f8838c4e850/crates/cargo-platform/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/core-foundation@0.10.1`
- Package manifest: [core-foundation/Cargo.toml](https://raw.githubusercontent.com/servo/core-foundation-rs/548b65cd3046bb46fc5cebb9f39e7bfd56eaeaa2/core-foundation/Cargo.toml)
- Workspace license declaration: [Cargo.toml](https://raw.githubusercontent.com/servo/core-foundation-rs/548b65cd3046bb46fc5cebb9f39e7bfd56eaeaa2/Cargo.toml), `MIT OR Apache-2.0`
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/core-foundation/0.10.1/source/.cargo_vcs_info.json), commit `548b65cd3046bb46fc5cebb9f39e7bfd56eaeaa2`, path `core-foundation`
- Actual texts: [LICENSE-APACHE](https://raw.githubusercontent.com/servo/core-foundation-rs/548b65cd3046bb46fc5cebb9f39e7bfd56eaeaa2/core-foundation/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/servo/core-foundation-rs/548b65cd3046bb46fc5cebb9f39e7bfd56eaeaa2/core-foundation/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/core-graphics@0.25.0`
- Package manifest: [core-graphics/Cargo.toml](https://raw.githubusercontent.com/servo/core-foundation-rs/14d8c7fb828a1d2c139dd345a6860b0e9648137b/core-graphics/Cargo.toml)
- Workspace license declaration: [Cargo.toml](https://raw.githubusercontent.com/servo/core-foundation-rs/14d8c7fb828a1d2c139dd345a6860b0e9648137b/Cargo.toml), `MIT OR Apache-2.0`
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/core-graphics/0.25.0/source/.cargo_vcs_info.json), commit `14d8c7fb828a1d2c139dd345a6860b0e9648137b`, path `core-graphics`
- Actual texts: [LICENSE-APACHE](https://raw.githubusercontent.com/servo/core-foundation-rs/14d8c7fb828a1d2c139dd345a6860b0e9648137b/core-graphics/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/servo/core-foundation-rs/14d8c7fb828a1d2c139dd345a6860b0e9648137b/core-graphics/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/dlopen2@0.8.2` and `pkg:cargo/dlopen2_derive@0.4.3`
- Exact manifests: [dlopen2/Cargo.toml](https://raw.githubusercontent.com/OpenByteDev/dlopen2/cc80e4a0a90d499b677fdf7743699b4b3a43a989/dlopen2/Cargo.toml), [dlopen2-derive/Cargo.toml](https://raw.githubusercontent.com/OpenByteDev/dlopen2/cc80e4a0a90d499b677fdf7743699b4b3a43a989/dlopen2-derive/Cargo.toml). They independently declare versions `0.8.2` and `0.4.3`, both `MIT`.
- Provenance: [dlopen2 .cargo_vcs_info.json](https://docs.rs/crate/dlopen2/0.8.2/source/.cargo_vcs_info.json) and [dlopen2_derive .cargo_vcs_info.json](https://docs.rs/crate/dlopen2_derive/0.4.3/source/.cargo_vcs_info.json), both commit `cc80e4a0a90d499b677fdf7743699b4b3a43a989`, package paths `dlopen2` and `dlopen2-derive`
- Shared actual upstream text: [repository LICENSE](https://raw.githubusercontent.com/OpenByteDev/dlopen2/cc80e4a0a90d499b677fdf7743699b4b3a43a989/LICENSE)
- SBOM expressions retained: `MIT` for both PURLs

### `pkg:cargo/dtoa-short@0.3.5`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/upsuper/dtoa-short/2d905cdb8b2e08163dc0d015f529877fe657b4ef/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/dtoa-short/0.3.5/source/.cargo_vcs_info.json), commit `2d905cdb8b2e08163dc0d015f529877fe657b4ef`
- Actual text: [LICENSE](https://raw.githubusercontent.com/upsuper/dtoa-short/2d905cdb8b2e08163dc0d015f529877fe657b4ef/LICENSE)
- SBOM expression retained: `MPL-2.0`

### `pkg:cargo/foldhash@0.2.0`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/orlp/foldhash/8f878c636fda9c9e93384824ea45e06d03f009f5/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/foldhash/0.2.0/source/.cargo_vcs_info.json), commit `8f878c636fda9c9e93384824ea45e06d03f009f5`
- Actual text: [LICENSE](https://raw.githubusercontent.com/orlp/foldhash/8f878c636fda9c9e93384824ea45e06d03f009f5/LICENSE)
- SBOM expression retained: `Zlib`

### `pkg:cargo/generic-array@0.14.7`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/fizyk20/generic-array/1397d2bb40c406901b7827161b73b34b056cbe3a/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/generic-array/0.14.7/source/.cargo_vcs_info.json), commit `1397d2bb40c406901b7827161b73b34b056cbe3a`
- Actual text: [LICENSE](https://raw.githubusercontent.com/fizyk20/generic-array/1397d2bb40c406901b7827161b73b34b056cbe3a/LICENSE)
- SBOM expression retained: `MIT`

### `pkg:cargo/heck@0.5.0`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/withoutboats/heck/070693322aee7c5c7fbee7c9964bf8d7d3a29c96/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/heck/0.5.0/source/.cargo_vcs_info.json), commit `070693322aee7c5c7fbee7c9964bf8d7d3a29c96`
- Actual texts: [LICENSE-APACHE](https://raw.githubusercontent.com/withoutboats/heck/070693322aee7c5c7fbee7c9964bf8d7d3a29c96/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/withoutboats/heck/070693322aee7c5c7fbee7c9964bf8d7d3a29c96/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

## Deliberately not marked verified

`pkg:cargo/ident_case@1.0.1` remains `not confirmed`. Its exact manifest declares `MIT/Apache-2.0`, but at the source commit `bf0d863e3006b40a0d923a81d7b2dd2db1136c2c` only a single MIT `LICENSE` file was found; separate Apache license files were not present. The mismatch is not papered over and needs separate resolution.

No other unverified package is changed in this batch. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
