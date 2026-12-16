# Version-pinned upstream Cargo license evidence — batch 03

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Seven previously unconfirmed Cargo PURLs are bound to actual upstream license files at immutable source commits. For each crates.io package, the source commit and `path_in_vcs` were read from that exact package version's embedded `.cargo_vcs_info.json`; the original `Cargo.toml` and all relevant license files were fetched from those pinned revisions. The source manifest's license expression was compared with the SBOM expression and retained unchanged.

The evidence register links to the upstream license files themselves. No SPDX template is substituted for an upstream file. The local-path column remains empty because the text is linked at its upstream source and no locally generated copy is used.

## Verified PURLs

### `pkg:cargo/option-ext@0.2.0`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/soc/option-ext/272f22fc9ea1ac6b08f01704af52c4ac338df4e2/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/option-ext/0.2.0/source/.cargo_vcs_info.json), commit `272f22fc9ea1ac6b08f01704af52c4ac338df4e2`
- Actual text: [LICENSE.txt](https://raw.githubusercontent.com/soc/option-ext/272f22fc9ea1ac6b08f01704af52c4ac338df4e2/LICENSE.txt)
- Manifest and SBOM expression retained: `MPL-2.0`

### `pkg:cargo/miniz_oxide@0.9.1`
- Exact manifest: [miniz_oxide/Cargo.toml](https://raw.githubusercontent.com/Frommi/miniz_oxide/4e582392df3a739d2b0dfd2c537dc33e8942be38/miniz_oxide/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/miniz_oxide/0.9.1/source/.cargo_vcs_info.json), commit `4e582392df3a739d2b0dfd2c537dc33e8942be38`, path `miniz_oxide`
- Actual upstream license files: [LICENSE](https://raw.githubusercontent.com/Frommi/miniz_oxide/4e582392df3a739d2b0dfd2c537dc33e8942be38/miniz_oxide/LICENSE), [LICENSE-APACHE.md](https://raw.githubusercontent.com/Frommi/miniz_oxide/4e582392df3a739d2b0dfd2c537dc33e8942be38/miniz_oxide/LICENSE-APACHE.md), [LICENSE-MIT.md](https://raw.githubusercontent.com/Frommi/miniz_oxide/4e582392df3a739d2b0dfd2c537dc33e8942be38/miniz_oxide/LICENSE-MIT.md), [LICENSE-ZLIB.md](https://raw.githubusercontent.com/Frommi/miniz_oxide/4e582392df3a739d2b0dfd2c537dc33e8942be38/miniz_oxide/LICENSE-ZLIB.md)
- Manifest and SBOM expression retained: `MIT OR Zlib OR Apache-2.0`

### `pkg:cargo/shlex@2.0.1`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/comex/rust-shlex/e82b1411beb7c92871c2c078c9ab415bbcf207ef/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/shlex/2.0.1/source/.cargo_vcs_info.json), commit `e82b1411beb7c92871c2c078c9ab415bbcf207ef`
- Actual upstream files: [LICENSE-APACHE](https://raw.githubusercontent.com/comex/rust-shlex/e82b1411beb7c92871c2c078c9ab415bbcf207ef/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/comex/rust-shlex/e82b1411beb7c92871c2c078c9ab415bbcf207ef/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/scopeguard@1.2.0`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/bluss/scopeguard/bb988222848d39b0b9037b29da3a3a1eb05ebf4b/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/scopeguard/1.2.0/source/.cargo_vcs_info.json), commit `bb988222848d39b0b9037b29da3a3a1eb05ebf4b`
- Actual upstream files: [LICENSE-APACHE](https://raw.githubusercontent.com/bluss/scopeguard/bb988222848d39b0b9037b29a3a1eb05ebf4b/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/bluss/scopeguard/bb988222848d39b0b9037b29a3a1eb05ebf4b/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/semver@1.0.28`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/dtolnay/semver/7625c7aa3f0e8ba21e099d1765bcebcb72aa8816/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/semver/1.0.28/source/.cargo_vcs_info.json), commit `7625c7aa3f0e8ba21e099d1765bcebcb72aa8816`
- Actual upstream files: [LICENSE-APACHE](https://raw.githubusercontent.com/dtolnay/semver/7625c7aa3f0e8ba21e099d1765bcebcb72aa8816/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/dtolnay/semver/7625c7aa3f0e8ba21e099d1765bcebcb72aa8816/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/powerfmt@0.2.1`
- Exact manifest: [powerfmt/Cargo.toml](https://raw.githubusercontent.com/jhpratt/powerfmt/3dd45162a7e64d6b354675e4282d0550dce8bfc8/powerfmt/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/powerfmt/0.2.1/source/.cargo_vcs_info.json), commit `3dd45162a7e64d6b354675e4282d0550dce8bfc8`, path `powerfmt`
- Actual upstream files: [LICENSE-Apache](https://raw.githubusercontent.com/jhpratt/powerfmt/3dd45162a7e64d6b354675e4282d0550dce8bfc8/powerfmt/LICENSE-Apache), [LICENSE-MIT](https://raw.githubusercontent.com/jhpratt/powerfmt/3dd45162a7e64d6b354675e4282d0550dce8bfc8/powerfmt/LICENSE-MIT)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/tracing@0.1.44`
- Exact manifest: [tracing/Cargo.toml](https://raw.githubusercontent.com/tokio-rs/tracing/2d55f6faf9be83e7e4634129fb96813241aac2b8/tracing/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/tracing/0.1.44/source/.cargo_vcs_info.json), commit `2d55f6faf9be83e7e4634129fb96813241aac2b8`, path `tracing`
- Actual upstream text: [LICENSE](https://raw.githubusercontent.com/tokio-rs/tracing/2d55f6faf9be83e7e4634129fb96813241aac2b8/tracing/LICENSE)
- Manifest and SBOM expression retained: `MIT`

## Exclusions

No other unverified package is changed in this batch. The separately versioned `percent-encoding` and `idna` source archives report dirty VCS states in their `.cargo_vcs_info.json`; those are not treated as clean commit-level proofs here. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
