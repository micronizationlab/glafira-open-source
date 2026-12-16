# Version-pinned upstream Cargo license evidence — batch 22

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verified crate

### `pkg:cargo/wasip2@1.0.4+wasi-0.2.12`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/wasip2/1.0.4%2Bwasi-0.2.12/source/.cargo_vcs_info.json) identifies source commit `1edbc7add705b075d28436b26057ca9aa5a5a492` and package path `crates/wasip2`.
- Exact package manifest: [crates/wasip2/Cargo.toml](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/Cargo.toml) declares version `1.0.4+wasi-0.2.12` and inherits the workspace license expression.
- Exact workspace manifest: [Cargo.toml](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/Cargo.toml) declares `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT`.
- All three license files are present in the same immutable package directory and archived byte-for-byte:
  - [LICENSE-APACHE](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/LICENSE-APACHE)
  - [LICENSE-Apache-2.0_WITH_LLVM-exception](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/LICENSE-Apache-2.0_WITH_LLVM-exception)
  - [LICENSE-MIT](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/LICENSE-MIT)

## Scope boundary

Only the `wasip2@1.0.4+wasi-0.2.12` evidence row and its three exact upstream license-text copies are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
