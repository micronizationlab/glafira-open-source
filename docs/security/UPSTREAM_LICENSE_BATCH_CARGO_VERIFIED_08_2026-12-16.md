# Version-pinned upstream Cargo license evidence — batch 08

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM: `docs/sbom/desktop-rust.cdx.json`
Evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Seven previously unconfirmed Cargo PURLs are bound to actual upstream license files at immutable release commits. Each commit is resolved from the upstream version tag, and the package `Cargo.toml` at that commit confirms the exact version and license expression. Every linked license file was fetched from the same commit.

The evidence register links directly to the real upstream license files. No SPDX template is substituted. For typenum, the tiny root `LICENSE` file is a selector containing the dual-license expression; the actual Apache and MIT texts are linked separately. All original SBOM expressions are preserved.

## Verified components

### `pkg:cargo/window-vibrancy@0.8.1`
- Exact upstream release: [source commit 74216857a010454ae4dd19618787f06b656747b3](https://github.com/tauri-apps/window-vibrancy/tree/74216857a010454ae4dd19618787f06b656747b3)
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/tauri-apps/window-vibrancy/74216857a010454ae4dd19618787f06b656747b3/Cargo.toml), version `0.8.1`, license `Apache-2.0 OR MIT`
- Actual upstream license text(s): [LICENSE-APACHE](https://raw.githubusercontent.com/tauri-apps/window-vibrancy/74216857a010454ae4dd19618787f06b656747b3/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/tauri-apps/window-vibrancy/74216857a010454ae4dd19618787f06b656747b3/LICENSE-MIT)
- SBOM expression retained: `Apache-2.0 OR MIT`

### `pkg:cargo/try-lock@0.2.5`
- Exact upstream release: [source commit fd160ecd9105e8afcc43dbea450a0ef6e5128cce](https://github.com/seanmonstar/try-lock/tree/fd160ecd9105e8afcc43dbea450a0ef6e5128cce)
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/seanmonstar/try-lock/fd160ecd9105e8afcc43dbea450a0ef6e5128cce/Cargo.toml), version `0.2.5`, license `MIT`
- Actual upstream license text(s): [LICENSE](https://raw.githubusercontent.com/seanmonstar/try-lock/fd160ecd9105e8afcc43dbea450a0ef6e5128cce/LICENSE)
- SBOM expression retained: `MIT`

### `pkg:cargo/want@0.3.2`
- Exact upstream release: [source commit 322291ce5a87c72ecfd83d383d0d7f5245cf72c6](https://github.com/seanmonstar/want/tree/322291ce5a87c72ecfd83d383d0d7f5245cf72c6)
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/seanmonstar/want/322291ce5a87c72ecfd83d383d0d7f5245cf72c6/Cargo.toml), version `0.3.2`, license `MIT`
- Actual upstream license text(s): [LICENSE](https://raw.githubusercontent.com/seanmonstar/want/322291ce5a87c72ecfd83d383d0d7f5245cf72c6/LICENSE)
- SBOM expression retained: `MIT`

### `pkg:cargo/typenum@1.20.1`
- Exact upstream release: [source commit 0db9a0f731981f29266b63586c29fa07e4477b1a](https://github.com/paholg/typenum/tree/0db9a0f731981f29266b63586c29fa07e4477b1a)
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/paholg/typenum/0db9a0f731981f29266b63586c29fa07e4477b1a/Cargo.toml), version `1.20.1`, license `MIT OR Apache-2.0`
- Upstream selector file: [LICENSE](https://raw.githubusercontent.com/paholg/typenum/0db9a0f731981f29266b63586c29fa07e4477b1a/LICENSE)
- Actual upstream license text(s): [LICENSE-APACHE](https://raw.githubusercontent.com/paholg/typenum/0db9a0f731981f29266b63586c29fa07e4477b1a/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/paholg/typenum/0db9a0f731981f29266b63586c29fa07e4477b1a/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/unicode-segmentation@1.14.0`
- Exact upstream release: [source commit 35ee5c10a5ff119d9e9197a475bd27fbe260978f](https://github.com/unicode-rs/unicode-segmentation/tree/35ee5c10a5ff119d9e9197a475bd27fbe260978f)
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/unicode-rs/unicode-segmentation/35ee5c10a5ff119d9e9197a475bd27fbe260978f/Cargo.toml), version `1.14.0`, license `MIT OR Apache-2.0`
- Actual upstream license text(s): [LICENSE-APACHE](https://raw.githubusercontent.com/unicode-rs/unicode-segmentation/35ee5c10a5ff119d9e9197a475bd27fbe260978f/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/unicode-rs/unicode-segmentation/35ee5c10a5ff119d9e9197a475bd27fbe260978f/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/string_cache@0.11.0`
- Exact upstream release: [source commit 0f6acf1c394f326dbf2adf9dfad2089cbdcf38ad](https://github.com/servo/string-cache/tree/0f6acf1c394f326dbf2adf9dfad2089cbdcf38ad)
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/servo/string-cache/0f6acf1c394f326dbf2adf9dfad2089cbdcf38ad/Cargo.toml), version `0.11.0`, license `MIT OR Apache-2.0`
- Actual upstream license text(s): [LICENSE-APACHE](https://raw.githubusercontent.com/servo/string-cache/0f6acf1c394f326dbf2adf9dfad2089cbdcf38ad/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/servo/string-cache/0f6acf1c394f326dbf2adf9dfad2089cbdcf38ad/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

### `pkg:cargo/mime@0.3.18`
- Exact upstream release: [source commit 89e3ef41c4b890a68a6ec002980ab14bff61d3d8](https://github.com/hyperium/mime/tree/89e3ef41c4b890a68a6ec002980ab14bff61d3d8)
- Exact manifest: [Cargo.toml](https://raw.githubusercontent.com/hyperium/mime/89e3ef41c4b890a68a6ec002980ab14bff61d3d8/Cargo.toml), version `0.3.18`, license `MIT OR Apache-2.0`
- Actual upstream license text(s): [LICENSE-APACHE](https://raw.githubusercontent.com/hyperium/mime/89e3ef41c4b890a68a6ec002980ab14bff61d3d8/LICENSE-APACHE), [LICENSE-MIT](https://raw.githubusercontent.com/hyperium/mime/89e3ef41c4b890a68a6ec002980ab14bff61d3d8/LICENSE-MIT)
- SBOM expression retained: `MIT OR Apache-2.0`

## Exclusions

No other unverified package is changed in this batch. No POM-only locator, fabricated text, SPDX normalization, root NOTICE, code, dependency, lockfile, SBOM-input, workflow or CI change is included.
