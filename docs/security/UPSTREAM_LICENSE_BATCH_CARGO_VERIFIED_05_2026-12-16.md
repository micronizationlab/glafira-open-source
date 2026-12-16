# Version-pinned upstream Cargo license evidence — batch 05 (Microsoft Windows crates)

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Seventeen previously unconfirmed PURLs are bound to actual package-local Microsoft `windows-rs` license files. Each referenced `Cargo.toml` was fetched from the pinned upstream commit and checked for the exact package name, version and `MIT OR Apache-2.0` declaration. Both license files were fetched from the same package path and commit.

For the three `windows-sys` releases, the commit is independently pinned by the exact crate's `.cargo_vcs_info.json`. The eleven-package `0.52.6` target family is tied to the same `windows-rs` commit as `windows-sys 0.59.0`; that exact `windows-sys` manifest depends on `windows-targets 0.52.6`, and all nine target-family manifests at that commit declare version `0.52.6`. The five `0.101.0` manifests are at the same release commit recorded by the exact `.cargo_vcs_info.json` for `windows-link`, `windows-strings` and `windows-sys`; docs.rs source metadata is unavailable for `windows-registry` and `windows-result`, so those two are explicitly marked as cross-checked against the shared release commit rather than as independently VCS-pinned.

The evidence register links directly to the real upstream license files. No SPDX text template is substituted. The SBOM expression is preserved verbatim; neither alternative is selected.

## Verified components

### Source commit `ac9f713f12ba61f08ad93636c7b5d602988b8320`

#### `pkg:cargo/windows-link@0.101.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/link/Cargo.toml)
- Exact crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/windows-link/0.101.0/source/.cargo_vcs_info.json), commit `ac9f713f12ba61f08ad93636c7b5d602988b8320`, path `crates/link`
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/link/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/link/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows-registry@0.101.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/registry/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/registry/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/registry/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows-result@0.101.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/result/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/result/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/result/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows-strings@0.101.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/strings/Cargo.toml)
- Exact crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/windows-strings/0.101.0/source/.cargo_vcs_info.json), commit `ac9f713f12ba61f08ad93636c7b5d602988b8320`, path `crates/strings`
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/strings/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/strings/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows-sys@0.101.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/sys/Cargo.toml)
- Exact crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/windows-sys/0.101.0/source/.cargo_vcs_info.json), commit `ac9f713f12ba61f08ad93636c7b5d602988b8320`, path `crates/sys`
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/sys/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/ac9f713f12ba61f08ad93636c7b5d602988b8320/crates/sys/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

### Source commit `308e08ec259027ebbef11b8ef838923626bf821e`

#### `pkg:cargo/windows-sys@0.59.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/sys/Cargo.toml)
- Exact crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/windows-sys/0.59.0/source/.cargo_vcs_info.json), commit `308e08ec259027ebbef11b8ef838923626bf821e`, path `crates/sys`
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/sys/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/sys/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows-targets@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/libs/targets/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/libs/targets/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/libs/targets/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_aarch64_gnullvm@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/aarch64_gnullvm/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/aarch64_gnullvm/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/aarch64_gnullvm/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_aarch64_msvc@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/aarch64_msvc/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/aarch64_msvc/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/aarch64_msvc/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_i686_gnu@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_gnu/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_gnu/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_gnu/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_i686_gnullvm@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_gnullvm/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_gnullvm/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_gnullvm/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_i686_msvc@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_msvc/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_msvc/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/i686_msvc/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_x86_64_gnu@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_gnu/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_gnu/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_gnu/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_x86_64_gnullvm@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_gnullvm/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_gnullvm/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_gnullvm/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

#### `pkg:cargo/windows_x86_64_msvc@0.52.6`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_msvc/Cargo.toml)
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_msvc/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/308e08ec259027ebbef11b8ef838923626bf821e/crates/targets/x86_64_msvc/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

### Source commit `3a605cba064b26f2a198ac58085f8c8836f47c38`

#### `pkg:cargo/windows-sys@0.52.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/3a605cba064b26f2a198ac58085f8c8836f47c38/crates/sys/Cargo.toml)
- Exact crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/windows-sys/0.52.0/source/.cargo_vcs_info.json), commit `3a605cba064b26f2a198ac58085f8c8836f47c38`, path `crates/sys`
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/3a605cba064b26f2a198ac58085f8c8836f47c38/crates/sys/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/3a605cba064b26f2a198ac58085f8c8836f47c38/crates/sys/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

### Source commit `ddf5ebbaea8c2377cd604a3a12b9828071f16367`

#### `pkg:cargo/windows-sys@0.45.0`
- Exact upstream manifest: [Cargo.toml](https://raw.githubusercontent.com/microsoft/windows-rs/ddf5ebbaea8c2377cd604a3a12b9828071f16367/crates/sys/Cargo.toml)
- Exact crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/windows-sys/0.45.0/source/.cargo_vcs_info.json), commit `ddf5ebbaea8c2377cd604a3a12b9828071f16367`, path `crates/sys`
- Actual package-local texts: [license-apache-2.0](https://raw.githubusercontent.com/microsoft/windows-rs/ddf5ebbaea8c2377cd604a3a12b9828071f16367/crates/sys/license-apache-2.0), [license-mit](https://raw.githubusercontent.com/microsoft/windows-rs/ddf5ebbaea8c2377cd604a3a12b9828071f16367/crates/sys/license-mit)
- Upstream manifest expression: `MIT OR Apache-2.0`

## Exclusions

The older `windows-targets 0.42.2` and its architecture-specific crates remain unconfirmed; they were not inferred from the 0.45.0 or 0.52.0 commits. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
