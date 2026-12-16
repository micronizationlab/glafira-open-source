# Version-pinned upstream Cargo license evidence — batch 07

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Four previously unconfirmed Cargo PURLs are bound to actual upstream license files. Exact package manifests were checked at the source revision associated with each published version. Where crates.io VCS metadata is available, the immutable commit and package path were read from the exact-version `.cargo_vcs_info.json`. Winnow uses its exact upstream release tag `v1.0.5`, resolved to commit `21b3ab2535a675768a170a851efda83253b9eb21`.

The evidence register links directly to the real upstream license files; no canonical SPDX template is substituted. Each SBOM expression is retained verbatim.

## Verified components

### `pkg:cargo/winnow@1.0.5`
- Exact upstream release tag: [v1.0.5](https://github.com/winnow-rs/winnow/tree/v1.0.5), resolved commit `21b3ab2535a675768a170a851efda83253b9eb21`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/winnow-rs/winnow/21b3ab2535a675768a170a851efda83253b9eb21/Cargo.toml), version `1.0.5`, license `MIT`
- Actual text: [LICENSE-MIT](https://raw.githubusercontent.com/winnow-rs/winnow/21b3ab2535a675768a170a851efda83253b9eb21/LICENSE-MIT)
- SBOM expression retained: `MIT`

### `pkg:cargo/wit-bindgen@0.57.1`
- Exact manifest: [crates/guest-rust/Cargo.toml](https://raw.githubusercontent.com/bytecodealliance/wit-bindgen/2e00369a643c0c8048b8636401e36b0cbf2dfb05/crates/guest-rust/Cargo.toml)
- Workspace manifest: [Cargo.toml](https://raw.githubusercontent.com/bytecodealliance/wit-bindgen/2e00369a643c0c8048b8636401e36b0cbf2dfb05/Cargo.toml), version `0.57.1`, license `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT`
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/wit-bindgen/0.57.1/source/.cargo_vcs_info.json), commit `2e00369a643c0c8048b8636401e36b0cbf2dfb05`, path `crates/guest-rust`
- Actual upstream texts: [LICENSE-APACHE](https://raw.githubusercontent.com/bytecodealliance/wit-bindgen/2e00369a643c0c8048b8636401e36b0cbf2dfb05/crates/guest-rust/LICENSE-APACHE), [LICENSE-Apache-2.0_WITH_LLVM-exception](https://raw.githubusercontent.com/bytecodealliance/wit-bindgen/2e00369a643c0c8048b8636401e36b0cbf2dfb05/crates/guest-rust/LICENSE-Apache-2.0_WITH_LLVM-exception), [LICENSE-MIT](https://raw.githubusercontent.com/bytecodealliance/wit-bindgen/2e00369a643c0c8048b8636401e36b0cbf2dfb05/crates/guest-rust/LICENSE-MIT)
- SBOM expression retained: `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT`

### `pkg:cargo/untrusted@0.9.0`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/briansmith/untrusted/89c8b8415f692d3803d183fc5fbf9ec08a6adcf4/Cargo.toml), version `0.9.0`, license `ISC`
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/untrusted/0.9.0/source/.cargo_vcs_info.json), commit `89c8b8415f692d3803d183fc5fbf9ec08a6adcf4`
- Actual text: [LICENSE.txt](https://raw.githubusercontent.com/briansmith/untrusted/89c8b8415f692d3803d183fc5fbf9ec08a6adcf4/LICENSE.txt)
- SBOM expression retained: `ISC`

### `pkg:cargo/zeroize@1.8.2`
- Exact manifest: [zeroize/Cargo.toml](https://raw.githubusercontent.com/RustCrypto/utils/c100874101bfd584870de5dde1b13dd92a17bf48/zeroize/Cargo.toml), version `1.8.2`, license `Apache-2.0 OR MIT`
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/zeroize/1.8.2/source/.cargo_vcs_info.json), commit `c100874101bfd584870de5dde1b13dd92a17bf48`, path `zeroize`
- Actual upstream texts: [LICENSE-APACHE](https://raw.githubusercontent.com/RustCrypto/utils/c100874101bfd584870de5dde1b13dd92a17bf48/zeroize/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/RustCrypto/utils/c100874101bfd584870de5dde1b13dd92a17bf48/zeroize/LICENSE-MIT)
- SBOM expression retained: `Apache-2.0 OR MIT`

## Exclusions

No other unverified package is changed in this batch. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
