# Version-pinned upstream Cargo license evidence — batch 11

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

The exact package version and SPDX expression were checked against the source manifest at the immutable revision associated with the published crate. All alternatives in the original SPDX expression are archived byte-for-byte from that same revision. The evidence ledger retains the original expressions unchanged.

## Verified crates

### 1. `pkg:cargo/png@0.18.1`

- Exact package source commit: [image-rs/image-png `2a3f980245e3ae38b82ade96533e7b450e8477bb`](https://github.com/image-rs/image-png/tree/2a3f980245e3ae38b82ade96533e7b450e8477bb).
- Exact manifest: [Cargo.toml](https://github.com/image-rs/image-png/blob/2a3f980245e3ae38b82ade96533e7b450e8477bb/Cargo.toml) declares `png`, version `0.18.1`, expression `MIT OR Apache-2.0`.
- Complete license alternatives from the same commit: [LICENSE-MIT](https://github.com/image-rs/image-png/blob/2a3f980245e3ae38b82ade96533e7b450e8477bb/LICENSE-MIT) and [LICENSE-APACHE](https://github.com/image-rs/image-png/blob/2a3f980245e3ae38b82ade96533e7b450e8477bb/LICENSE-APACHE).
- Archived exact texts:
  - [png-0.18.1-LICENSE-MIT.txt](../licenses/upstream/png-0.18.1-LICENSE-MIT.txt)
  - [png-0.18.1-LICENSE-APACHE-2.0.txt](../licenses/upstream/png-0.18.1-LICENSE-APACHE-2.0.txt)

### 2. `pkg:cargo/tracing-core@0.1.37`

- Exact upstream release tag: [tokio-rs/tracing `tracing-core-0.1.37`](https://github.com/tokio-rs/tracing/tree/tracing-core-0.1.37).
- Tag resolves to commit: `0f4fd7c8b86fc730cbfbcb5ac34e5d40e4e8a160`.
- Exact package manifest: [tracing-core/Cargo.toml](https://github.com/tokio-rs/tracing/blob/tracing-core-0.1.37/tracing-core/Cargo.toml) declares `tracing-core`, version `0.1.37`, license `MIT`.
- Complete upstream license: [LICENSE](https://github.com/tokio-rs/tracing/blob/tracing-core-0.1.37/LICENSE).
- Archived exact text: [tracing-core-0.1.37-LICENSE-MIT.txt](../licenses/upstream/tracing-core-0.1.37-LICENSE-MIT.txt).

## Scope boundary

Only these two pending Cargo evidence rows and their three exact upstream license-text copies are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed. Remaining pending records are untouched.
