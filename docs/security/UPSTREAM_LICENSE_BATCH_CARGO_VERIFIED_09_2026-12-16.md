# Version-pinned upstream Cargo license evidence — batch 09

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Four previously unconfirmed Cargo PURLs are bound to actual version-specific license files.

- `idna` and `percent-encoding`: the exact published crates.io source archives are exposed by docs.rs at their exact package versions. The package manifests and Apache/MIT files are linked directly from those versioned source archives. Their `.cargo_vcs_info.json` records mark the source checkout dirty, so no clean upstream commit is asserted; the exact published package files are the evidence.
- `winapi` architecture packages: both exact package manifests at the pinned upstream `winapi-rs` commit declare version `0.4.0` and the literal license field `MIT/Apache-2.0`. The package-local Apache and MIT files were fetched from the same commit. The non-standard license expression is preserved exactly and is not rewritten as SPDX OR.

## Verified components

### `pkg:cargo/idna@1.1.0`
- Exact published package source: [Cargo.toml.orig](https://docs.rs/crate/idna/1.1.0/source/Cargo.toml.orig), version `1.1.0`, license `MIT OR Apache-2.0`
- VCS metadata: [exact .cargo_vcs_info.json](https://docs.rs/crate/idna/1.1.0/source/.cargo_vcs_info.json) reports a dirty source checkout; therefore this entry is grounded in the exact versioned published crate archive rather than a claimed clean Git commit.
- Actual package license files: [LICENSE-APACHE](https://docs.rs/crate/idna/1.1.0/source/LICENSE-APACHE), [LICENSE-MIT](https://docs.rs/crate/idna/1.1.0/source/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/percent-encoding@2.3.2`
- Exact published package source: [Cargo.toml.orig](https://docs.rs/crate/percent-encoding/2.3.2/source/Cargo.toml.orig), version `2.3.2`, license `MIT OR Apache-2.0`
- VCS metadata: [exact .cargo_vcs_info.json](https://docs.rs/crate/percent-encoding/2.3.2/source/.cargo_vcs_info.json) reports a dirty source checkout; therefore this entry is grounded in the exact versioned published crate archive rather than a claimed clean Git commit.
- Actual package license files: [LICENSE-APACHE](https://docs.rs/crate/percent-encoding/2.3.2/source/LICENSE-APACHE), [LICENSE-MIT](https://docs.rs/crate/percent-encoding/2.3.2/source/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/winapi-i686-pc-windows-gnu@0.4.0`
- Exact package manifest: [i686/Cargo.toml](https://raw.githubusercontent.com/retep998/winapi-rs/5b1829956ef645f3c2f8236ba18bb198ca4c2468/i686/Cargo.toml), version `0.4.0`, literal license field `MIT/Apache-2.0`
- Actual package-local texts: [LICENSE-APACHE](https://raw.githubusercontent.com/retep998/winapi-rs/5b1829956ef645f3c2f8236ba18bb198ca4c2468/i686/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/retep998/winapi-rs/5b1829956ef645f3c2f8236ba18bb198ca4c2468/i686/LICENSE-MIT)
- SBOM expression retained exactly: `MIT/Apache-2.0`

### `pkg:cargo/winapi-x86_64-pc-windows-gnu@0.4.0`
- Exact package manifest: [x86_64/Cargo.toml](https://raw.githubusercontent.com/retep998/winapi-rs/5b1829956ef645f3c2f8236ba18bb198ca4c2468/x86_64/Cargo.toml), version `0.4.0`, literal license field `MIT/Apache-2.0`
- Actual package-local texts: [LICENSE-APACHE](https://raw.githubusercontent.com/retep998/winapi-rs/5b1829956ef645f3c2f8236ba18bb198ca4c2468/x86_64/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/retep998/winapi-rs/5b1829956ef645f3c2f8236ba18bb198ca4c2468/x86_64/LICENSE-MIT)
- SBOM expression retained exactly: `MIT/Apache-2.0`

## Exclusions

No other unverified package is changed in this batch. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
