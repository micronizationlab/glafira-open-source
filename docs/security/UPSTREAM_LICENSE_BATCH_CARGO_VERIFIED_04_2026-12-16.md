# Version-pinned upstream Cargo license evidence — batch 04 (Microsoft Windows crates)

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Thirteen previously unconfirmed Cargo PURLs are bound to actual Microsoft `windows-rs` upstream license files. For every package, the exact version's `.cargo_vcs_info.json` was checked for the immutable source commit and `path_in_vcs`. The package `Cargo.toml` at that commit was fetched and confirmed to declare the exact package version and `MIT OR Apache-2.0`. Both package-local upstream license files were fetched from the same commit and path.

Two immutable upstream commits are involved:
- `32c3144490c016fe496a0aed769bce60987a2e9d` for eleven packages.
- `d468916ac27a36fb8a12bafc1bf5c0ec2fe92238` for `windows-link 0.2.1` and `windows-threading 0.2.1`.

The evidence register links to both actual license files for each component. The SBOM expression is preserved verbatim; neither alternative is selected.

## Verified PURLs

### `pkg:cargo/windows@0.62.2`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/windows/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows/0.62.2/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/windows`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/windows/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/windows/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-collections@0.3.2`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/collections/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-collections/0.3.2/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/collections`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/collections/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/collections/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-core@0.62.2`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/core/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-core/0.62.2/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/core`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/core/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/core/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-future@0.3.2`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/future/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-future/0.3.2/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/future`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/future/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/future/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-implement@0.60.2`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/implement/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-implement/0.60.2/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/implement`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/implement/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/implement/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-interface@0.59.3`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/interface/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-interface/0.59.3/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/interface`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/interface/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/interface/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-numerics@0.3.1`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/numerics/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-numerics/0.3.1/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/numerics`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/numerics/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/numerics/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-result@0.4.1`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/result/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-result/0.4.1/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/result`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/result/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/result/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-strings@0.5.1`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/strings/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-strings/0.5.1/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/strings`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/strings/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/strings/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-sys@0.61.2`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/sys/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-sys/0.61.2/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/sys`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/sys/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/sys/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-version@0.1.7`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/version/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-version/0.1.7/source/.cargo_vcs_info.json), commit `32c3144490c016fe496a0aed769bce60987a2e9d`, path `crates/libs/version`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/version/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/32c3144490c016fe496a0aed769bce60987a2e9d/crates/libs/version/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-link@0.2.1`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/d468916ac27a36fb8a12bafc1bf5c0ec2fe92238/crates/libs/link/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-link/0.2.1/source/.cargo_vcs_info.json), commit `d468916ac27a36fb8a12bafc1bf5c0ec2fe92238`, path `crates/libs/link`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/d468916ac27a36fb8a12bafc1bf5c0ec2fe92238/crates/libs/link/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/d468916ac27a36fb8a12bafc1bf5c0ec2fe92238/crates/libs/link/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/windows-threading@0.2.1`
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/d468916ac27a36fb8a12bafc1bf5c0ec2fe92238/crates/libs/threading/Cargo.toml)
- Provenance: [exact crate .cargo_vcs_info.json](https://docs.rs/crate/windows-threading/0.2.1/source/.cargo_vcs_info.json), commit `d468916ac27a36fb8a12bafc1bf5c0ec2fe92238`, path `crates/libs/threading`
- Actual upstream texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/d468916ac27a36fb8a12bafc1bf5c0ec2fe92238/crates/libs/threading/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/d468916ac27a36fb8a12bafc1bf5c0ec2fe92238/crates/libs/threading/license-mit)
- Manifest and SBOM expression retained: `MIT OR Apache-2.0`

## Exclusions

This batch does not include other Windows versions or package families merely because they share the same repository. The `windows-link 0.101.0`, `windows-result 0.101.0`, `windows-strings 0.101.0`, older `windows-sys` versions and architecture-specific target crates remain unconfirmed until their own exact source commits and manifests are checked. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
