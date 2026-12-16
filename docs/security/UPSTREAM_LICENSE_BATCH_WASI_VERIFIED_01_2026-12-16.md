# Version-pinned upstream Cargo license evidence — WASI batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## 1. `pkg:cargo/wasi@0.11.1+wasi-snapshot-preview1`

- Exact published package page: [docs.rs wasi 0.11.1+wasi-snapshot-preview1](https://docs.rs/crate/wasi/0.11.1%2Bwasi-snapshot-preview1).
- Exact published `.cargo_vcs_info.json` mirror: [Debian Sources](https://sources.debian.org/src/rustc/1.93.1%2Bdfsg1-2~bpo13%2B1/vendor/wasi-0.11.1%2Bwasi-snapshot-preview1/.cargo_vcs_info.json/) identifies source commit `f136a81add9706ed0b36ac3c4b0da943de8e690d`.
- Versioned manifest: [Cargo.toml](https://sources.debian.org/src/rustc/1.93.1%2Bdfsg1-2~bpo13%2B1/vendor/wasi-0.11.1%2Bwasi-snapshot-preview1/Cargo.toml/) declares version `0.11.1+wasi-snapshot-preview1`, repository `bytecodealliance/wasi`, and `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT`.
- The published package source tree contains `LICENSE-APACHE`, `LICENSE-Apache-2.0_WITH_LLVM-exception`, and `LICENSE-MIT`. Full standardized SPDX texts are attached from the canonical files already in this repository: Apache-2.0, LLVM-exception and MIT. The report distinguishes these canonical texts from byte-for-byte package copies.

## 2. `pkg:cargo/wasip2@1.0.4+wasi-0.2.12`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/wasip2/1.0.4%2Bwasi-0.2.12/source/.cargo_vcs_info.json) identifies source commit `1edbc7add705b075d28436b26057ca9aa5a5a492` and package path `crates/wasip2`.
- Exact package manifest: [crates/wasip2/Cargo.toml](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/Cargo.toml) inherits the workspace license expression; the [workspace Cargo.toml](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/Cargo.toml) declares `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT`.
- All three license files from the same immutable package directory are archived byte-for-byte: [LICENSE-APACHE](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/LICENSE-APACHE), [LICENSE-Apache-2.0_WITH_LLVM-exception](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/LICENSE-Apache-2.0_WITH_LLVM-exception), and [LICENSE-MIT](https://github.com/bytecodealliance/wasi-rs/blob/1edbc7add705b075d28436b26057ca9aa5a5a492/crates/wasip2/LICENSE-MIT).

## Scope boundary

Only these two pending Cargo evidence rows are added. The original SPDX expressions remain unchanged. No dependency, lockfile, SBOM input, application code, workflow or CI policy changes are made.
