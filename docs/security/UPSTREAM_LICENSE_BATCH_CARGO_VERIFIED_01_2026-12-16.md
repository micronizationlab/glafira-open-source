# Version-pinned upstream Cargo license evidence — batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Seven previously unconfirmed Cargo PURLs are now bound to actual upstream license files. For registry-published crates, the immutable upstream commit was read from the exact-version crate's embedded `.cargo_vcs_info.json` on docs.rs. The exact package manifest and license file(s) were then fetched from that source commit. The Servo workspace uses the exact `v0.38.0` release tag; its `macros/Cargo.toml` independently confirms `cssparser-macros 0.7.1`.

The evidence CSV points directly to each actual upstream LICENSE file. The path column is intentionally blank in this batch: the license text is linked at its upstream source, not replaced with a canonical SPDX template or a locally synthesized copy. Source commit pins and exact manifest links are documented below. All SBOM license expressions are preserved verbatim.

## Verified PURLs

### `pkg:cargo/adler2@2.0.1`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/oyvindln/adler2/89a031a0f42eeff31c70dc598b398cbf31f1680f/Cargo.toml)
- Version provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/adler2/2.0.1/source/.cargo_vcs_info.json), source commit `89a031a0f42eeff31c70dc598b398cbf31f1680f`
- Actual texts: [LICENSE-0BSD](https://raw.githubusercontent.com/oyvindln/adler2/89a031a0f42eeff31c70dc598b398cbf31f1680f/LICENSE-0BSD), [LICENSE-APACHE](https://raw.githubusercontent.com/oyvindln/adler2/89a031a0f42eeff31c70dc598b398cbf31f1680f/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/oyvindln/adler2/89a031a0f42eeff31c70dc598b398cbf31f1680f/LICENSE-MIT)
- SBOM expression retained: `0BSD OR MIT OR Apache-2.0`

### `pkg:cargo/alloc-stdlib@0.3.0`
- Exact manifest: [alloc-stdlib/Cargo.toml](https://raw.githubusercontent.com/dropbox/rust-alloc-no-stdlib/0a81fd6928ea3b33c8cd484aa4575d50ffb98012/alloc-stdlib/Cargo.toml)
- Version provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/alloc-stdlib/0.3.0/source/.cargo_vcs_info.json), source commit `0a81fd6928ea3b33c8cd484aa4575d50ffb98012`, package path `alloc-stdlib`
- Actual text: [LICENSE](https://raw.githubusercontent.com/dropbox/rust-alloc-no-stdlib/0a81fd6928ea3b33c8cd484aa4575d50ffb98012/LICENSE)
- SBOM expression retained: `BSD-3-Clause`

### `pkg:cargo/bit-set@0.11.1`
- Exact manifest: [set/Cargo.toml](https://raw.githubusercontent.com/contain-rs/bit-vec/cd5b4392be151fb507f3bdbf71ce1e73885dbc28/set/Cargo.toml)
- Version provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/bit-set/0.11.1/source/.cargo_vcs_info.json), source commit `cd5b4392be151fb507f3bdbf71ce1e73885dbc28`, package path `set`
- Actual texts: [set/LICENSE-APACHE](https://raw.githubusercontent.com/contain-rs/bit-vec/cd5b4392be151fb507f3bdbf71ce1e73885dbc28/set/LICENSE-APACHE), [set/LICENSE-MIT](https://raw.githubusercontent.com/contain-rs/bit-vec/cd5b4392be151fb507f3bdbf71ce1e73885dbc28/set/LICENSE-MIT)
- SBOM expression retained: `Apache-2.0 OR MIT`

### `pkg:cargo/const-oid@0.10.3`
- Exact manifest: [const-oid/Cargo.toml](https://raw.githubusercontent.com/RustCrypto/formats/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/Cargo.toml)
- Version provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/const-oid/0.10.3/source/.cargo_vcs_info.json), source commit `3c35e972cd4bbaf72c947364fdb964f8f95c3e9a`, package path `const-oid`
- Actual texts: [LICENSE-APACHE](https://raw.githubusercontent.com/RustCrypto/formats/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/RustCrypto/formats/3c35e972cd4bbaf72c947364fdb964f8f95c3e9a/const-oid/LICENSE-MIT)
- SBOM expression retained: `Apache-2.0 OR MIT`

### `pkg:cargo/cssparser-macros@0.7.1`
- Exact workspace release: [servo/rust-cssparser v0.38.0](https://github.com/servo/rust-cssparser/tree/d128a90e1203fc4afb959420d6dc5e24f77a3191)
- Exact package manifest: [macros/Cargo.toml](https://raw.githubusercontent.com/servo/rust-cssparser/d128a90e1203fc4afb959420d6dc5e24f77a3191/macros/Cargo.toml), which declares version `0.7.1` and `MPL-2.0`
- Actual text: [workspace LICENSE](https://raw.githubusercontent.com/servo/rust-cssparser/d128a90e1203fc4afb959420d6dc5e24f77a3191/LICENSE)
- The existing `cssparser 0.38.0` archive was compared byte-for-byte with this upstream release LICENSE and is already linked by the `cssparser` PURL.
- SBOM expression retained: `MPL-2.0`

### `pkg:cargo/dirs-sys@0.5.0`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/dirs-dev/dirs-sys-rs/8bcd4aa2c35990d57a2cff2953793525fc42709c/Cargo.toml)
- Version provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/dirs-sys/0.5.0/source/.cargo_vcs_info.json), source commit `8bcd4aa2c35990d57a2cff2953793525fc42709c`
- Actual texts: [LICENSE-APACHE](https://raw.githubusercontent.com/dirs-dev/dirs-sys-rs/8bcd4aa2c35990d57a2cff2953793525fc42709c/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/dirs-dev/dirs-sys-rs/8bcd4aa2c35990d57a2cff2953793525fc42709c/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/ring@0.17.14`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df/Cargo.toml)
- Version provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/ring/0.17.14/source/.cargo_vcs_info.json), source commit `2723abbca9e83347d82b056d5b239c6604f786df`
- Actual upstream files: [LICENSE](https://raw.githubusercontent.com/briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df/LICENSE), [LICENSE-other-bits](https://raw.githubusercontent.com/briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df/LICENSE-other-bits), [LICENSE-BoringSSL](https://raw.githubusercontent.com/briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df/LICENSE-BoringSSL), [once_cell LICENSE-APACHE](https://raw.githubusercontent.com/briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df/src/polyfill/once_cell/LICENSE-APACHE), [once_cell LICENSE-MIT](https://raw.githubusercontent.com/briansmith/ring/2723abbca9e83347d82b056d5b239c6604f786df/src/polyfill/once_cell/LICENSE-MIT)
- SBOM expression retained: `Apache-2.0 AND ISC`. Embedded once_cell notices are retained as separately linked upstream files; the SBOM expression is not rewritten.

## Explicitly not included

The separate `dirs 7.0.0` component remains `not confirmed`: its upstream repository is Codeberg, and its exact-version license files were not retrieved in this batch. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
