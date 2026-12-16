# Upstream license evidence — Cargo batch 02 (100 records)

Date: 2026-12-16  
Repository: `micronizationlab/glafira-open-source`  
SBOM source: `docs/sbom/desktop-rust.cdx.json`  
Evidence ledger: `docs/dependencies/sbom-notice-evidence.csv`

## Scope and method

This batch adds exactly 100 distinct Cargo PURLs that were marked `not confirmed` in the evidence ledger before this change. Every package name and version was matched against its exact upstream release-tag `Cargo.toml`; where the package inherits version or license metadata from a workspace, the exact-tag workspace manifest is linked as well.

The upstream release's own license file(s) are linked for each component. The local text archive stores the corresponding canonical SPDX 3.29.0 license text(s), not a byte-for-byte copy of project-specific upstream headers. The upstream file links remain the authoritative source for any copyright notices or project-specific additions. Original SBOM license-expression strings are preserved verbatim; unusual strings such as slash-separated expressions are not silently rewritten.

Each record is bound to the CycloneDX component's artifact SHA-256 and Cargo dependency kind. This keeps the license evidence tied to the exact component artifact recorded in the desktop Rust SBOM, rather than only to a crate name.

## NOTICE and provenance

The inspected version-tag trees were searched for standalone NOTICE/NOTICE.md and COPYING files, including nested package paths. No separate NOTICE file was identified for these 100 selected components. This records what is present in the tagged source trees; it does not infer a license grant or rule out notices supplied separately by downstream distributions. The component digest and dependency kind above bind each record to `desktop-rust.cdx.json`; see [the SBOM provenance notes](https://github.com/micronizationlab/glafira-open-source/blob/main/docs/sbom/README.md) for the Cargo.lock-to-SBOM process.

## 100 verified package bindings

### 001. `pkg:cargo/alloc-no-stdlib@3.0.0`

- **SBOM component:** `alloc-no-stdlib@3.0.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `BSD-3-Clause` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `c2fb6cfd47bf496ff64095c20eaba0c201404ee38714d4142fcfa1dc334fcc7a`
- **Upstream release:** [`dropbox/rust-alloc-no-stdlib` @ `3.0.0`](https://github.com/dropbox/rust-alloc-no-stdlib/tree/3.0.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/dropbox/rust-alloc-no-stdlib/blob/3.0.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/dropbox/rust-alloc-no-stdlib/3.0.0/LICENSE)
- **Archived canonical SPDX text(s):** [`BSD-3-Clause`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/BSD-3-Clause-LICENSE-SPDX-3.29.0.txt)

### 002. `pkg:cargo/dpi@0.1.2`

- **SBOM component:** `dpi@0.1.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 AND MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `d8b14ccef22fc6f5a8f4d7d768562a182c04ce9a3b3157b91390b52ddfdf1a76`
- **Upstream release:** [`rust-windowing/winit` @ `dpi_v0.1.2`](https://github.com/rust-windowing/winit/tree/dpi_v0.1.2)
- **Exact package manifest:** [`dpi/Cargo.toml`](https://github.com/rust-windowing/winit/blob/dpi_v0.1.2/dpi/Cargo.toml)
- **Upstream license file(s):** [`dpi/LICENSE`](https://raw.githubusercontent.com/rust-windowing/winit/dpi_v0.1.2/dpi/LICENSE); [`dpi/LICENSE-LIBM-MIT`](https://raw.githubusercontent.com/rust-windowing/winit/dpi_v0.1.2/dpi/LICENSE-LIBM-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 003. `pkg:cargo/hyper-rustls@0.27.10`

- **SBOM component:** `hyper-rustls@0.27.10` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR ISC OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `dfa8e654703247911e29c23fbeaa261834bd9bb74efba2f9acddc37bfb127f53`
- **Upstream release:** [`rustls/hyper-rustls` @ `v/0.27.10`](https://github.com/rustls/hyper-rustls/tree/v/0.27.10)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rustls/hyper-rustls/blob/v/0.27.10/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/hyper-rustls/v/0.27.10/LICENSE-APACHE); [`LICENSE-ISC`](https://raw.githubusercontent.com/rustls/hyper-rustls/v/0.27.10/LICENSE-ISC); [`LICENSE-MIT`](https://raw.githubusercontent.com/rustls/hyper-rustls/v/0.27.10/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`ISC`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/ISC-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 004. `pkg:cargo/jni@0.21.1`

- **SBOM component:** `jni@0.21.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT/Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `1a87aa2bb7d2af34197c04845522473242e1aa17c12f4935d5856491a7fb8c97`
- **Upstream release:** [`jni-rs/jni-rs` @ `v0.21.1`](https://github.com/jni-rs/jni-rs/tree/v0.21.1)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/jni-rs/jni-rs/blob/v0.21.1/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-APACHE`](https://raw.githubusercontent.com/jni-rs/jni-rs/v0.21.1/LICENSE-APACHE); [`LICENSE-MIT`](https://raw.githubusercontent.com/jni-rs/jni-rs/v0.21.1/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 005. `pkg:cargo/keyboard-types@0.8.3`

- **SBOM component:** `keyboard-types@0.8.3` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `0fbe853b403ae61a04233030ae8a79d94975281ed9770a1f9e246732b534b28d`
- **Upstream release:** [`rust-windowing/keyboard-types` @ `v0.8.3`](https://github.com/rust-windowing/keyboard-types/tree/v0.8.3)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-windowing/keyboard-types/blob/v0.8.3/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-windowing/keyboard-types/v0.8.3/LICENSE-APACHE); [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-windowing/keyboard-types/v0.8.3/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 006. `pkg:cargo/libdbus-sys@0.2.7`

- **SBOM component:** `libdbus-sys@0.2.7` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0/MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `328c4789d42200f1eeec05bd86c9c13c7f091d2ba9a6ea35acdf51f31bc0f043`
- **Upstream release:** [`diwic/dbus-rs` @ `dbus-v0.9.12`](https://github.com/diwic/dbus-rs/tree/dbus-v0.9.12)
- **Exact package manifest:** [`libdbus-sys/Cargo.toml`](https://github.com/diwic/dbus-rs/blob/dbus-v0.9.12/libdbus-sys/Cargo.toml)
- **Upstream license file(s):** [`libdbus-sys/LICENSE-APACHE`](https://raw.githubusercontent.com/diwic/dbus-rs/dbus-v0.9.12/libdbus-sys/LICENSE-APACHE); [`libdbus-sys/LICENSE-MIT`](https://raw.githubusercontent.com/diwic/dbus-rs/dbus-v0.9.12/libdbus-sys/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 007. `pkg:cargo/libloading@0.9.1`

- **SBOM component:** `libloading@0.9.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `ISC` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `a1832accd5a4ca2795ace4d05d15c4039be15b62d3b950eff99746a990e3cc10`
- **Upstream release:** [`nagisa/rust_libloading` @ `0.9.1`](https://github.com/nagisa/rust_libloading/tree/0.9.1)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/nagisa/rust_libloading/blob/0.9.1/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/nagisa/rust_libloading/0.9.1/LICENSE)
- **Archived canonical SPDX text(s):** [`ISC`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/ISC-LICENSE-SPDX-3.29.0.txt)

### 008. `pkg:cargo/linux-raw-sys@0.12.1`

- **SBOM component:** `linux-raw-sys@0.12.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `32a66949e030da00e8c7d4434b251670a91556f4144941d37452769c25d58a53`
- **Upstream release:** [`sunfishcode/linux-raw-sys` @ `v0.12.1`](https://github.com/sunfishcode/linux-raw-sys/tree/v0.12.1)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/sunfishcode/linux-raw-sys/blob/v0.12.1/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-APACHE`](https://raw.githubusercontent.com/sunfishcode/linux-raw-sys/v0.12.1/LICENSE-APACHE); [`LICENSE-Apache-2.0_WITH_LLVM-exception`](https://raw.githubusercontent.com/sunfishcode/linux-raw-sys/v0.12.1/LICENSE-Apache-2.0_WITH_LLVM-exception); [`LICENSE-MIT`](https://raw.githubusercontent.com/sunfishcode/linux-raw-sys/v0.12.1/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`LLVM-exception`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/LLVM-exception-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 009. `pkg:cargo/num_enum@0.7.6`

- **SBOM component:** `num_enum@0.7.6` in `desktop-rust.cdx.json`
- **SBOM license expression:** `BSD-3-Clause OR MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `5d0bca838442ec211fa11de3a8b0e0e8f3a4522575b5c4c06ed722e005036f26`
- **Upstream release:** [`illicitonion/num_enum` @ `0.7.6`](https://github.com/illicitonion/num_enum/tree/0.7.6)
- **Exact package manifest:** [`num_enum/Cargo.toml`](https://github.com/illicitonion/num_enum/blob/0.7.6/num_enum/Cargo.toml)
- **Upstream license file(s):** [`num_enum/LICENSE-BSD`](https://raw.githubusercontent.com/illicitonion/num_enum/0.7.6/num_enum/LICENSE-BSD); [`num_enum/LICENSE-MIT`](https://raw.githubusercontent.com/illicitonion/num_enum/0.7.6/num_enum/LICENSE-MIT); [`num_enum/LICENSE-APACHE`](https://raw.githubusercontent.com/illicitonion/num_enum/0.7.6/num_enum/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`BSD-3-Clause`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/BSD-3-Clause-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 010. `pkg:cargo/num_enum_derive@0.7.6`

- **SBOM component:** `num_enum_derive@0.7.6` in `desktop-rust.cdx.json`
- **SBOM license expression:** `BSD-3-Clause OR MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `680998035259dcfcafe653688bf2aa6d3e2dc05e98be6ab46afb089dc84f1df8`
- **Upstream release:** [`illicitonion/num_enum` @ `0.7.6`](https://github.com/illicitonion/num_enum/tree/0.7.6)
- **Exact package manifest:** [`num_enum_derive/Cargo.toml`](https://github.com/illicitonion/num_enum/blob/0.7.6/num_enum_derive/Cargo.toml)
- **Upstream license file(s):** [`num_enum_derive/LICENSE-BSD`](https://raw.githubusercontent.com/illicitonion/num_enum/0.7.6/num_enum_derive/LICENSE-BSD); [`num_enum_derive/LICENSE-MIT`](https://raw.githubusercontent.com/illicitonion/num_enum/0.7.6/num_enum_derive/LICENSE-MIT); [`num_enum_derive/LICENSE-APACHE`](https://raw.githubusercontent.com/illicitonion/num_enum/0.7.6/num_enum_derive/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`BSD-3-Clause`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/BSD-3-Clause-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 011. `pkg:cargo/once_cell@1.21.4`

- **SBOM component:** `once_cell@1.21.4` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `9f7c3e4beb33f85d45ae3e3a1792185706c8e16d043238c593331cc7cd313b50`
- **Upstream release:** [`matklad/once_cell` @ `v1.21.4`](https://github.com/matklad/once_cell/tree/v1.21.4)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/matklad/once_cell/blob/v1.21.4/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/matklad/once_cell/v1.21.4/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/matklad/once_cell/v1.21.4/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 012. `pkg:cargo/openssl-probe@0.2.2`

- **SBOM component:** `openssl-probe@0.2.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `7e036b411754132fd6b74e94b74e9a13c5cf606fa93d1885c35860d3060820b1`
- **Upstream release:** [`rustls/openssl-probe` @ `0.2.2`](https://github.com/rustls/openssl-probe/tree/0.2.2)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rustls/openssl-probe/blob/0.2.2/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rustls/openssl-probe/0.2.2/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/openssl-probe/0.2.2/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 013. `pkg:cargo/pkg-config@0.3.34`

- **SBOM component:** `pkg-config@0.3.34` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `f6b464fbc74e149a392436b17d523f769e057cb6877f6a5c4618bc6f11800548`
- **Upstream release:** [`rust-lang/pkg-config-rs` @ `0.3.34`](https://github.com/rust-lang/pkg-config-rs/tree/0.3.34)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-lang/pkg-config-rs/blob/0.3.34/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/pkg-config-rs/0.3.34/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/pkg-config-rs/0.3.34/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 014. `pkg:cargo/proc-macro-crate@3.5.0`

- **SBOM component:** `proc-macro-crate@3.5.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `e67ba7e9b2b56446f1d419b1d807906278ffa1a658a8a5d8a39dcb1f5a78614f`
- **Upstream release:** [`bkchr/proc-macro-crate` @ `v3.5.0`](https://github.com/bkchr/proc-macro-crate/tree/v3.5.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/bkchr/proc-macro-crate/blob/v3.5.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/bkchr/proc-macro-crate/v3.5.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/bkchr/proc-macro-crate/v3.5.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 015. `pkg:cargo/proc-macro2@1.0.107`

- **SBOM component:** `proc-macro2@1.0.107` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `985e7ec9bb745e6ce6535b544d84d6cd6f7ad8bd711c398938ae983b91a766d9`
- **Upstream release:** [`dtolnay/proc-macro2` @ `1.0.107`](https://github.com/dtolnay/proc-macro2/tree/1.0.107)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/dtolnay/proc-macro2/blob/1.0.107/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/dtolnay/proc-macro2/1.0.107/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/dtolnay/proc-macro2/1.0.107/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 016. `pkg:cargo/quick-xml@0.42.0`

- **SBOM component:** `quick-xml@0.42.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `41b1177fdf999d2321d3fb46ff47159d9c1fb9ad66a4879f8c50a0b504615e9b`
- **Upstream release:** [`tafia/quick-xml` @ `v0.42.0`](https://github.com/tafia/quick-xml/tree/v0.42.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tafia/quick-xml/blob/v0.42.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT.md`](https://raw.githubusercontent.com/tafia/quick-xml/v0.42.0/LICENSE-MIT.md)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 017. `pkg:cargo/quote@1.0.47`

- **SBOM component:** `quote@1.0.47` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `1fbf4db142a473a8d80c26bbf18454ed458bf8d26c8219c331daecfdbd079001`
- **Upstream release:** [`dtolnay/quote` @ `1.0.47`](https://github.com/dtolnay/quote/tree/1.0.47)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/dtolnay/quote/blob/1.0.47/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/dtolnay/quote/1.0.47/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/dtolnay/quote/1.0.47/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 018. `pkg:cargo/raw-window-handle@0.6.2`

- **SBOM component:** `raw-window-handle@0.6.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0 OR Zlib` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `20675572f6f24e9e76ef639bc5552774ed45f1c30e2951e1e99c59888861c539`
- **Upstream release:** [`rust-windowing/raw-window-handle` @ `v0.6.2`](https://github.com/rust-windowing/raw-window-handle/tree/v0.6.2)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-windowing/raw-window-handle/blob/v0.6.2/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT.md`](https://raw.githubusercontent.com/rust-windowing/raw-window-handle/v0.6.2/LICENSE-MIT.md); [`LICENSE-APACHE.md`](https://raw.githubusercontent.com/rust-windowing/raw-window-handle/v0.6.2/LICENSE-APACHE.md); [`LICENSE-ZLIB.md`](https://raw.githubusercontent.com/rust-windowing/raw-window-handle/v0.6.2/LICENSE-ZLIB.md)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`Zlib`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Zlib-LICENSE-SPDX.txt)

### 019. `pkg:cargo/reqwest@0.13.5`

- **SBOM component:** `reqwest@0.13.5` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `16a1cfa75cc186dd73d5818e510e042e40927bccc9c236b061cea97e1eb08029`
- **Upstream release:** [`seanmonstar/reqwest` @ `v0.13.5`](https://github.com/seanmonstar/reqwest/tree/v0.13.5)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/seanmonstar/reqwest/blob/v0.13.5/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/seanmonstar/reqwest/v0.13.5/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/seanmonstar/reqwest/v0.13.5/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 020. `pkg:cargo/rustc-hash@2.1.4`

- **SBOM component:** `rustc-hash@2.1.4` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `ca420ddf5554e546a707e0ecb8bd311d505ee00b40982a7064b8bdc48aa59336`
- **Upstream release:** [`rust-lang/rustc-hash` @ `v2.1.4`](https://github.com/rust-lang/rustc-hash/tree/v2.1.4)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-lang/rustc-hash/blob/v2.1.4/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/rustc-hash/v2.1.4/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/rustc-hash/v2.1.4/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 021. `pkg:cargo/rustc_version@0.4.1`

- **SBOM component:** `rustc_version@0.4.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `cfcb3a22ef46e85b45de6ee7e79d063319ebb6594faafcf1c225ea92ab6e9b92`
- **Upstream release:** [`djc/rustc-version-rs` @ `v0.4.1`](https://github.com/djc/rustc-version-rs/tree/v0.4.1)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/djc/rustc-version-rs/blob/v0.4.1/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/djc/rustc-version-rs/v0.4.1/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/djc/rustc-version-rs/v0.4.1/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 022. `pkg:cargo/rustix@1.1.6`

- **SBOM component:** `rustix@1.1.6` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `e5e76742e5294153d4dde1207dbec5bdd81eef6fabdc0d2118babadabfd858aa`
- **Upstream release:** [`bytecodealliance/rustix` @ `v1.1.6`](https://github.com/bytecodealliance/rustix/tree/v1.1.6)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/bytecodealliance/rustix/blob/v1.1.6/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-APACHE`](https://raw.githubusercontent.com/bytecodealliance/rustix/v1.1.6/LICENSE-APACHE); [`LICENSE-Apache-2.0_WITH_LLVM-exception`](https://raw.githubusercontent.com/bytecodealliance/rustix/v1.1.6/LICENSE-Apache-2.0_WITH_LLVM-exception); [`LICENSE-MIT`](https://raw.githubusercontent.com/bytecodealliance/rustix/v1.1.6/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`LLVM-exception`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/LLVM-exception-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 023. `pkg:cargo/rustls@0.23.49`

- **SBOM component:** `rustls@0.23.49` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR ISC OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `4f50569e424c72a5b49c9f321ca3ecde65f8eb362d4e4c97d651575eb6bec11f`
- **Upstream release:** [`rustls/rustls` @ `v/0.23.49`](https://github.com/rustls/rustls/tree/v/0.23.49)
- **Exact package manifest:** [`rustls/Cargo.toml`](https://github.com/rustls/rustls/blob/v/0.23.49/rustls/Cargo.toml)
- **Upstream license file(s):** [`rustls/LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/rustls/v/0.23.49/rustls/LICENSE-APACHE); [`rustls/LICENSE-ISC`](https://raw.githubusercontent.com/rustls/rustls/v/0.23.49/rustls/LICENSE-ISC); [`rustls/LICENSE-MIT`](https://raw.githubusercontent.com/rustls/rustls/v/0.23.49/rustls/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`ISC`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/ISC-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 024. `pkg:cargo/rustls-native-certs@0.8.5`

- **SBOM component:** `rustls-native-certs@0.8.5` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR ISC OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `4a073f5dc7469f984c52ad2752b63b0807745133b6de880b7b64c1ac4c48aec4`
- **Upstream release:** [`rustls/rustls-native-certs` @ `v/0.8.5`](https://github.com/rustls/rustls-native-certs/tree/v/0.8.5)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rustls/rustls-native-certs/blob/v/0.8.5/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/rustls-native-certs/v/0.8.5/LICENSE-APACHE); [`LICENSE-ISC`](https://raw.githubusercontent.com/rustls/rustls-native-certs/v/0.8.5/LICENSE-ISC); [`LICENSE-MIT`](https://raw.githubusercontent.com/rustls/rustls-native-certs/v/0.8.5/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`ISC`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/ISC-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 025. `pkg:cargo/rustls-pki-types@1.16.0`

- **SBOM component:** `rustls-pki-types@1.16.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `102f35f7de7b06d8c61f1cff6592f5253e0dea431c74867aad5dfd70f44663fb`
- **Upstream release:** [`rustls/pki-types` @ `v/1.16.0`](https://github.com/rustls/pki-types/tree/v/1.16.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rustls/pki-types/blob/v/1.16.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rustls/pki-types/v/1.16.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/pki-types/v/1.16.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 026. `pkg:cargo/rustls-webpki@0.103.17`

- **SBOM component:** `rustls-webpki@0.103.17` in `desktop-rust.cdx.json`
- **SBOM license expression:** `ISC` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `e3a0760a887c14823fca5a1c970b01d47c328c696c0c64829d1df50e8f853fd5`
- **Upstream release:** [`rustls/webpki` @ `v/0.103.17`](https://github.com/rustls/webpki/tree/v/0.103.17)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rustls/webpki/blob/v/0.103.17/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/rustls/webpki/v/0.103.17/LICENSE)
- **Archived canonical SPDX text(s):** [`ISC`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/ISC-LICENSE-SPDX-3.29.0.txt)

### 027. `pkg:cargo/rustversion@1.0.23`

- **SBOM component:** `rustversion@1.0.23` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `cf54715a573b99ac80df0bc206da022bcd442c974952c7b9720069370852e21f`
- **Upstream release:** [`dtolnay/rustversion` @ `1.0.23`](https://github.com/dtolnay/rustversion/tree/1.0.23)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/dtolnay/rustversion/blob/1.0.23/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/dtolnay/rustversion/1.0.23/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/dtolnay/rustversion/1.0.23/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 028. `pkg:cargo/schemars@0.8.22`

- **SBOM component:** `schemars@0.8.22` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3fbf2ae1b8bc8e02df939598064d22402220cd5bbcca1c76f7d6a310974d5615`
- **Upstream release:** [`GREsau/schemars` @ `v0.8.22`](https://github.com/GREsau/schemars/tree/v0.8.22)
- **Exact package manifest:** [`schemars/Cargo.toml`](https://github.com/GREsau/schemars/blob/v0.8.22/schemars/Cargo.toml)
- **Upstream license file(s):** [`schemars/LICENSE`](https://raw.githubusercontent.com/GREsau/schemars/v0.8.22/schemars/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 029. `pkg:cargo/schemars_derive@0.8.22`

- **SBOM component:** `schemars_derive@0.8.22` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `32e265784ad618884abaea0600a9adf15393368d840e0222d101a072f3f7534d`
- **Upstream release:** [`GREsau/schemars` @ `v0.8.22`](https://github.com/GREsau/schemars/tree/v0.8.22)
- **Exact package manifest:** [`schemars_derive/Cargo.toml`](https://github.com/GREsau/schemars/blob/v0.8.22/schemars_derive/Cargo.toml)
- **Upstream license file(s):** [`schemars_derive/LICENSE`](https://raw.githubusercontent.com/GREsau/schemars/v0.8.22/schemars_derive/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 030. `pkg:cargo/security-framework@3.7.0`

- **SBOM component:** `security-framework@3.7.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `b7f4bc775c73d9a02cde8bf7b2ec4c9d12743edf609006c7facc23998404cd1d`
- **Upstream release:** [`kornelski/rust-security-framework` @ `v3.7.0`](https://github.com/kornelski/rust-security-framework/tree/v3.7.0)
- **Exact package manifest:** [`security-framework/Cargo.toml`](https://github.com/kornelski/rust-security-framework/blob/v3.7.0/security-framework/Cargo.toml)
- **Upstream license file(s):** [`security-framework/LICENSE-MIT`](https://raw.githubusercontent.com/kornelski/rust-security-framework/v3.7.0/security-framework/LICENSE-MIT); [`security-framework/LICENSE-APACHE`](https://raw.githubusercontent.com/kornelski/rust-security-framework/v3.7.0/security-framework/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 031. `pkg:cargo/security-framework-sys@2.17.0`

- **SBOM component:** `security-framework-sys@2.17.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `6ce2691df843ecc5d231c0b14ece2acc3efb62c0a398c7e1d875f3983ce020e3`
- **Upstream release:** [`kornelski/rust-security-framework` @ `v3.7.0`](https://github.com/kornelski/rust-security-framework/tree/v3.7.0)
- **Exact package manifest:** [`security-framework-sys/Cargo.toml`](https://github.com/kornelski/rust-security-framework/blob/v3.7.0/security-framework-sys/Cargo.toml)
- **Upstream license file(s):** [`security-framework-sys/LICENSE-MIT`](https://raw.githubusercontent.com/kornelski/rust-security-framework/v3.7.0/security-framework-sys/LICENSE-MIT); [`security-framework-sys/LICENSE-APACHE`](https://raw.githubusercontent.com/kornelski/rust-security-framework/v3.7.0/security-framework-sys/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 032. `pkg:cargo/sha2@0.10.9`

- **SBOM component:** `sha2@0.10.9` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `a7507d819769d01a365ab707794a4084392c824f54a7a6a7862f8c3d0892b283`
- **Upstream release:** [`RustCrypto/hashes` @ `sha2-v0.10.9`](https://github.com/RustCrypto/hashes/tree/sha2-v0.10.9)
- **Exact package manifest:** [`sha2/Cargo.toml`](https://github.com/RustCrypto/hashes/blob/sha2-v0.10.9/sha2/Cargo.toml)
- **Upstream license file(s):** [`sha2/LICENSE-MIT`](https://raw.githubusercontent.com/RustCrypto/hashes/sha2-v0.10.9/sha2/LICENSE-MIT); [`sha2/LICENSE-APACHE`](https://raw.githubusercontent.com/RustCrypto/hashes/sha2-v0.10.9/sha2/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 033. `pkg:cargo/sha2@0.11.3`

- **SBOM component:** `sha2@0.11.3` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `820083d430c52864bf834423fc988cbcf61685d6f9d22a765a64e3f6cfe3521c`
- **Upstream release:** [`RustCrypto/hashes` @ `sha2-v0.11.3`](https://github.com/RustCrypto/hashes/tree/sha2-v0.11.3)
- **Exact package manifest:** [`sha2/Cargo.toml`](https://github.com/RustCrypto/hashes/blob/sha2-v0.11.3/sha2/Cargo.toml)
- **Upstream license file(s):** [`sha2/LICENSE-MIT`](https://raw.githubusercontent.com/RustCrypto/hashes/sha2-v0.11.3/sha2/LICENSE-MIT); [`sha2/LICENSE-APACHE`](https://raw.githubusercontent.com/RustCrypto/hashes/sha2-v0.11.3/sha2/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 034. `pkg:cargo/simd-adler32@0.3.10`

- **SBOM component:** `simd-adler32@0.3.10` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3a219298ac11a56ea9a6d2120044824d6f01aeb034955e7af7bc16858527deea`
- **Upstream release:** [`mcountryman/simd-adler32` @ `v0.3.10`](https://github.com/mcountryman/simd-adler32/tree/v0.3.10)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/mcountryman/simd-adler32/blob/v0.3.10/Cargo.toml)
- **Upstream license file(s):** [`LICENSE.md`](https://raw.githubusercontent.com/mcountryman/simd-adler32/v0.3.10/LICENSE.md)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 035. `pkg:cargo/simdutf8@0.1.5`

- **SBOM component:** `simdutf8@0.1.5` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `e3a9fe34e3e7a50316060351f37187a3f546bce95496156754b601a5fa71b76e`
- **Upstream release:** [`rusticstuff/simdutf8` @ `v0.1.5`](https://github.com/rusticstuff/simdutf8/tree/v0.1.5)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rusticstuff/simdutf8/blob/v0.1.5/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rusticstuff/simdutf8/v0.1.5/LICENSE-MIT); [`LICENSE-Apache`](https://raw.githubusercontent.com/rusticstuff/simdutf8/v0.1.5/LICENSE-Apache)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 036. `pkg:cargo/slab@0.4.12`

- **SBOM component:** `slab@0.4.12` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `0c790de23124f9ab44544d7ac05d60440adc586479ce501c1d6d7da3cd8c9cf5`
- **Upstream release:** [`tokio-rs/slab` @ `v0.4.12`](https://github.com/tokio-rs/slab/tree/v0.4.12)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tokio-rs/slab/blob/v0.4.12/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/tokio-rs/slab/v0.4.12/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 037. `pkg:cargo/smallvec@1.16.6`

- **SBOM component:** `smallvec@1.16.6` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3244542535d5de959d90ec55d1b5ff0fd2bb7b1310223907d5f11932847f7b59`
- **Upstream release:** [`smallvec/smallvec` @ `v1.16.6`](https://github.com/smallvec/smallvec/tree/v1.16.6)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/smallvec/smallvec/blob/v1.16.6/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/smallvec/smallvec/v1.16.6/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/smallvec/smallvec/v1.16.6/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 038. `pkg:cargo/socket2@0.6.7`

- **SBOM component:** `socket2@0.6.7` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `6c82ecb6d3ec0fdcb95f7888314ae961077031c05fb6977ed0f27dab5433f17b`
- **Upstream release:** [`rust-lang/socket2` @ `v0.6.7`](https://github.com/rust-lang/socket2/tree/v0.6.7)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-lang/socket2/blob/v0.6.7/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/socket2/v0.6.7/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/socket2/v0.6.7/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 039. `pkg:cargo/softbuffer@0.4.8`

- **SBOM component:** `softbuffer@0.4.8` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `aac18da81ebbf05109ab275b157c22a653bb3c12cf884450179942f81bcbf6c3`
- **Upstream release:** [`rust-windowing/softbuffer` @ `v0.4.8`](https://github.com/rust-windowing/softbuffer/tree/v0.4.8)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-windowing/softbuffer/blob/v0.4.8/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-windowing/softbuffer/v0.4.8/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-windowing/softbuffer/v0.4.8/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 040. `pkg:cargo/strsim@0.11.1`

- **SBOM component:** `strsim@0.11.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `7da8b5736845d9f2fcb837ea5d9e2628564b3b043a70948a3f0b778838c5fb4f`
- **Upstream release:** [`rapidfuzz/strsim-rs` @ `v0.11.1`](https://github.com/rapidfuzz/strsim-rs/tree/v0.11.1)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rapidfuzz/strsim-rs/blob/v0.11.1/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/rapidfuzz/strsim-rs/v0.11.1/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 041. `pkg:cargo/subtle@2.6.1`

- **SBOM component:** `subtle@2.6.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `BSD-3-Clause` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `13c2bddecc57b384dee18652358fb23172facb8a2c51ccc10d74c157bdea3292`
- **Upstream release:** [`dalek-cryptography/subtle` @ `2.6.1`](https://github.com/dalek-cryptography/subtle/tree/2.6.1)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/dalek-cryptography/subtle/blob/2.6.1/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/dalek-cryptography/subtle/2.6.1/LICENSE)
- **Archived canonical SPDX text(s):** [`BSD-3-Clause`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/BSD-3-Clause-LICENSE-SPDX-3.29.0.txt)

### 042. `pkg:cargo/swift-rs@1.0.9`

- **SBOM component:** `swift-rs@1.0.9` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `cefd87076fd385308ee4aff597256c902f1fbb4d031de1558efc12f8ffefadd9`
- **Upstream release:** [`Brendonovich/swift-rs` @ `1.0.9`](https://github.com/Brendonovich/swift-rs/tree/1.0.9)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/Brendonovich/swift-rs/blob/1.0.9/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/Brendonovich/swift-rs/1.0.9/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/Brendonovich/swift-rs/1.0.9/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 043. `pkg:cargo/tar@0.4.46`

- **SBOM component:** `tar@0.4.46` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3f6221d9a6003c78398e3b239969f352578258df48c8eb051caadae0015bc840`
- **Upstream release:** [`composefs/tar-rs` @ `0.4.46`](https://github.com/composefs/tar-rs/tree/0.4.46)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/composefs/tar-rs/blob/0.4.46/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/composefs/tar-rs/0.4.46/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/composefs/tar-rs/0.4.46/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 044. `pkg:cargo/target-lexicon@0.13.5`

- **SBOM component:** `target-lexicon@0.13.5` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 WITH LLVM-exception` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `adb6935a6f5c20170eeceb1a3835a49e12e19d792f6dd344ccc76a985ca5a6ca`
- **Upstream release:** [`bytecodealliance/target-lexicon` @ `v0.13.5`](https://github.com/bytecodealliance/target-lexicon/tree/v0.13.5)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/bytecodealliance/target-lexicon/blob/v0.13.5/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/bytecodealliance/target-lexicon/v0.13.5/LICENSE)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`LLVM-exception`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/LLVM-exception-LICENSE-SPDX-3.29.0.txt)

### 045. `pkg:cargo/tauri-plugin-updater@2.13.3`

- **SBOM component:** `tauri-plugin-updater@2.13.3` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `855a336eb389d2c1502244fd48fa2d8cb487a430f691bbaed025195f99a04489`
- **Upstream release:** [`tauri-apps/plugins-workspace` @ `updater-v2.13.3`](https://github.com/tauri-apps/plugins-workspace/tree/updater-v2.13.3)
- **Exact package manifest:** [`plugins/updater/Cargo.toml`](https://github.com/tauri-apps/plugins-workspace/blob/updater-v2.13.3/plugins/updater/Cargo.toml)
- **Workspace metadata:** [root `Cargo.toml`](https://github.com/tauri-apps/plugins-workspace/blob/updater-v2.13.3/Cargo.toml)
- **Upstream license file(s):** [`plugins/updater/LICENSE_APACHE-2.0`](https://raw.githubusercontent.com/tauri-apps/plugins-workspace/updater-v2.13.3/plugins/updater/LICENSE_APACHE-2.0); [`plugins/updater/LICENSE_MIT`](https://raw.githubusercontent.com/tauri-apps/plugins-workspace/updater-v2.13.3/plugins/updater/LICENSE_MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 046. `pkg:cargo/tauri-winres@0.3.7`

- **SBOM component:** `tauri-winres@0.3.7` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `c52bb6904475a6ca662f15ef787f18ade61d5740a1ee12c45d3b748efdb6f796`
- **Upstream release:** [`tauri-apps/winres` @ `winres-v0.3.7`](https://github.com/tauri-apps/winres/tree/winres-v0.3.7)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tauri-apps/winres/blob/winres-v0.3.7/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/tauri-apps/winres/winres-v0.3.7/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 047. `pkg:cargo/tempfile@3.27.0`

- **SBOM component:** `tempfile@3.27.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `32497e9a4c7b38532efcdebeef879707aa9f794296a4f0244f6f69e9bc8574bd`
- **Upstream release:** [`Stebalien/tempfile` @ `v3.27.0`](https://github.com/Stebalien/tempfile/tree/v3.27.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/Stebalien/tempfile/blob/v3.27.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/Stebalien/tempfile/v3.27.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/Stebalien/tempfile/v3.27.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 048. `pkg:cargo/tokio-rustls@0.26.6`

- **SBOM component:** `tokio-rustls@0.26.6` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `c9cc2678c2cdd569ef8215e2afd7954ada2ae20b4fdd2c5fe6139a3b02d105db`
- **Upstream release:** [`rustls/tokio-rustls` @ `v/0.26.6`](https://github.com/rustls/tokio-rustls/tree/v/0.26.6)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rustls/tokio-rustls/blob/v/0.26.6/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rustls/tokio-rustls/v/0.26.6/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/tokio-rustls/v/0.26.6/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 049. `pkg:cargo/tower-http@0.6.11`

- **SBOM component:** `tower-http@0.6.11` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `4cfcf7e2740e6fc6d4d688b4ef00650406bb94adf4731e43c096c3a19fe40840`
- **Upstream release:** [`tower-rs/tower-http` @ `tower-http-0.6.11`](https://github.com/tower-rs/tower-http/tree/tower-http-0.6.11)
- **Exact package manifest:** [`tower-http/Cargo.toml`](https://github.com/tower-rs/tower-http/blob/tower-http-0.6.11/tower-http/Cargo.toml)
- **Upstream license file(s):** [`tower-http/LICENSE`](https://raw.githubusercontent.com/tower-rs/tower-http/tower-http-0.6.11/tower-http/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 050. `pkg:cargo/tray-icon@0.27.0`

- **SBOM component:** `tray-icon@0.27.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `19886363e700addca09f3787a1394eda88a80c89b9305f96effb9ea5ce09146d`
- **Upstream release:** [`tauri-apps/tray-icon` @ `tray-icon-v0.27.0`](https://github.com/tauri-apps/tray-icon/tree/tray-icon-v0.27.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tauri-apps/tray-icon/blob/tray-icon-v0.27.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/tauri-apps/tray-icon/tray-icon-v0.27.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/tauri-apps/tray-icon/tray-icon-v0.27.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 051. `pkg:cargo/uuid@1.29.3`

- **SBOM component:** `uuid@1.29.3` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3c14b15dffa2f4bd712103e857140aa04a4f2ff6e955c77d7eb8e53ee02a3b64`
- **Upstream release:** [`uuid-rs/uuid` @ `v1.29.3`](https://github.com/uuid-rs/uuid/tree/v1.29.3)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/uuid-rs/uuid/blob/v1.29.3/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/uuid-rs/uuid/v1.29.3/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/uuid-rs/uuid/v1.29.3/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 052. `pkg:cargo/wry@0.58.2`

- **SBOM component:** `wry@0.58.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `a9fadb3ce0a4ec6f7acddf364af8bbf14f5a1e532e5d5eed3b8141cdd3b3a774`
- **Upstream release:** [`tauri-apps/wry` @ `wry-v0.58.2`](https://github.com/tauri-apps/wry/tree/wry-v0.58.2)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tauri-apps/wry/blob/wry-v0.58.2/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/tauri-apps/wry/wry-v0.58.2/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/tauri-apps/wry/wry-v0.58.2/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 053. `pkg:cargo/xattr@1.7.0`

- **SBOM component:** `xattr@1.7.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `963d6fab92d5504b971dc8bd90ca743c2575e590bc8071ea5bc571598667ae08`
- **Upstream release:** [`Stebalien/xattr` @ `v1.7.0`](https://github.com/Stebalien/xattr/tree/v1.7.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/Stebalien/xattr/blob/v1.7.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/Stebalien/xattr/v1.7.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/Stebalien/xattr/v1.7.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 054. `pkg:cargo/web-time@1.1.0`

- **SBOM component:** `web-time@1.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `5a6580f308b1fad9207618087a65c04e7a10bc77e02c8e84e9b00dd4b12fa0bb`
- **Upstream release:** [`daxpedda/web-time` @ `v1.1.0`](https://github.com/daxpedda/web-time/tree/v1.1.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/daxpedda/web-time/blob/v1.1.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/daxpedda/web-time/v1.1.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/daxpedda/web-time/v1.1.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 055. `pkg:cargo/utf8_iter@1.1.0`

- **SBOM component:** `utf8_iter@1.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `af3bd9d3e571c26fcce9d033b87ea5ab061b8d2ffe9b7a5675d810d68f03edf0`
- **Upstream release:** [`hsivonen/utf8_iter` @ `v1.1.0`](https://github.com/hsivonen/utf8_iter/tree/v1.1.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/hsivonen/utf8_iter/blob/v1.1.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/hsivonen/utf8_iter/v1.1.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/hsivonen/utf8_iter/v1.1.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 056. `pkg:cargo/utf_types@1.0.0`

- **SBOM component:** `utf_types@1.0.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3a3b425286980a367278453f3b6d28cdcb134b574e5a35824a6ff5eebad50bb6`
- **Upstream release:** [`hsivonen/utf_types` @ `v1.0.0`](https://github.com/hsivonen/utf_types/tree/v1.0.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/hsivonen/utf_types/blob/v1.0.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/hsivonen/utf_types/v1.0.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/hsivonen/utf_types/v1.0.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 057. `pkg:cargo/zip@4.6.1`

- **SBOM component:** `zip@4.6.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `caa8cd6af31c3b31c6631b8f483848b91589021b28fffe50adada48d4f4d2ed1`
- **Upstream release:** [`zip-rs/zip2` @ `v4.6.1`](https://github.com/zip-rs/zip2/tree/v4.6.1)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/zip-rs/zip2/blob/v4.6.1/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/zip-rs/zip2/v4.6.1/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 058. `pkg:cargo/zmij@1.0.23`

- **SBOM component:** `zmij@1.0.23` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `29666d0abbfad1e3dc4dcf6144730dd3a3ab225bbbdac83319345b1b44ccfc1b`
- **Upstream release:** [`dtolnay/zmij` @ `1.0.23`](https://github.com/dtolnay/zmij/tree/1.0.23)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/dtolnay/zmij/blob/1.0.23/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/dtolnay/zmij/1.0.23/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 059. `pkg:cargo/num-conv@0.2.2`

- **SBOM component:** `num-conv@0.2.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `521739c6d2bac4aa25192232afe6841231376b2b26d4d9fae5ecf8ca5772e441`
- **Upstream release:** [`jhpratt/num-conv` @ `v0.2.2`](https://github.com/jhpratt/num-conv/tree/v0.2.2)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/jhpratt/num-conv/blob/v0.2.2/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/jhpratt/num-conv/v0.2.2/LICENSE-MIT); [`LICENSE-Apache`](https://raw.githubusercontent.com/jhpratt/num-conv/v0.2.2/LICENSE-Apache)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 060. `pkg:cargo/hashbrown@0.12.3`

- **SBOM component:** `hashbrown@0.12.3` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `8a9ee70c43aaf417c914396645a0fa852624801b24ebb7ae78fe8272889ac888`
- **Upstream release:** [`rust-lang/hashbrown` @ `v0.12.3`](https://github.com/rust-lang/hashbrown/tree/v0.12.3)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-lang/hashbrown/blob/v0.12.3/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/hashbrown/v0.12.3/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/hashbrown/v0.12.3/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 061. `pkg:cargo/hashbrown@0.17.2`

- **SBOM component:** `hashbrown@0.17.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `735eaa21a6a5ffb2e84362faaeb90c05ba8e19797ca30428478cb6ea3a4921bc`
- **Upstream release:** [`rust-lang/hashbrown` @ `v0.17.2`](https://github.com/rust-lang/hashbrown/tree/v0.17.2)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-lang/hashbrown/blob/v0.17.2/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/hashbrown/v0.17.2/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/hashbrown/v0.17.2/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 062. `pkg:cargo/system-deps@7.0.8`

- **SBOM component:** `system-deps@7.0.8` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `396a35feb67335377e0251fcbc1092fc85c484bd4e3a7a54319399da127796e7`
- **Upstream release:** [`gdesmott/system-deps` @ `v7.0.8`](https://github.com/gdesmott/system-deps/tree/v7.0.8)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/gdesmott/system-deps/blob/v7.0.8/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/gdesmott/system-deps/v7.0.8/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/gdesmott/system-deps/v7.0.8/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 063. `pkg:cargo/miniz_oxide@0.8.9`

- **SBOM component:** `miniz_oxide@0.8.9` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Zlib OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `1fa76a2c86f704bdb222d66965fb3d63269ce38518b83cb0575fca855ebb6316`
- **Upstream release:** [`Frommi/miniz_oxide` @ `0.8.9`](https://github.com/Frommi/miniz_oxide/tree/0.8.9)
- **Exact package manifest:** [`miniz_oxide/Cargo.toml`](https://github.com/Frommi/miniz_oxide/blob/0.8.9/miniz_oxide/Cargo.toml)
- **Upstream license file(s):** [`miniz_oxide/LICENSE-MIT.md`](https://raw.githubusercontent.com/Frommi/miniz_oxide/0.8.9/miniz_oxide/LICENSE-MIT.md); [`miniz_oxide/LICENSE-APACHE.md`](https://raw.githubusercontent.com/Frommi/miniz_oxide/0.8.9/miniz_oxide/LICENSE-APACHE.md); [`miniz_oxide/LICENSE-ZLIB.md`](https://raw.githubusercontent.com/Frommi/miniz_oxide/0.8.9/miniz_oxide/LICENSE-ZLIB.md)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`Zlib`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Zlib-LICENSE-SPDX.txt)

### 064. `pkg:cargo/wasm-bindgen@0.2.130`

- **SBOM component:** `wasm-bindgen@0.2.130` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `a0181c14ddd6c7b8b0b0132a5f1ea2f32be0d893cd3ea97b6e3b28886b8a3d1c`
- **Upstream release:** [`wasm-bindgen/wasm-bindgen` @ `0.2.130`](https://github.com/wasm-bindgen/wasm-bindgen/tree/0.2.130)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.130/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 065. `pkg:cargo/wasm-bindgen-futures@0.4.80`

- **SBOM component:** `wasm-bindgen-futures@0.4.80` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `5e14e0327cb5368ad60ccb22d04a9827a693c95a926d8d125e9fa39e0baec501`
- **Upstream release:** [`wasm-bindgen/wasm-bindgen` @ `0.2.130`](https://github.com/wasm-bindgen/wasm-bindgen/tree/0.2.130)
- **Exact package manifest:** [`crates/futures/Cargo.toml`](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.130/crates/futures/Cargo.toml)
- **Upstream license file(s):** [`crates/futures/LICENSE-MIT`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/futures/LICENSE-MIT); [`crates/futures/LICENSE-APACHE`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/futures/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 066. `pkg:cargo/wasm-bindgen-macro@0.2.130`

- **SBOM component:** `wasm-bindgen-macro@0.2.130` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `6e931a02a39abdbf66966fc35902b5ed58344750a70885bed4ebb3d8eaf28ed9`
- **Upstream release:** [`wasm-bindgen/wasm-bindgen` @ `0.2.130`](https://github.com/wasm-bindgen/wasm-bindgen/tree/0.2.130)
- **Exact package manifest:** [`crates/macro/Cargo.toml`](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.130/crates/macro/Cargo.toml)
- **Upstream license file(s):** [`crates/macro/LICENSE-MIT`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/macro/LICENSE-MIT); [`crates/macro/LICENSE-APACHE`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/macro/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 067. `pkg:cargo/wasm-bindgen-macro-support@0.2.130`

- **SBOM component:** `wasm-bindgen-macro-support@0.2.130` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `2ca4b54280e455bd831e33a6b8e734baf432fe63fbc35c42ac14ce67a043a53a`
- **Upstream release:** [`wasm-bindgen/wasm-bindgen` @ `0.2.130`](https://github.com/wasm-bindgen/wasm-bindgen/tree/0.2.130)
- **Exact package manifest:** [`crates/macro-support/Cargo.toml`](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.130/crates/macro-support/Cargo.toml)
- **Upstream license file(s):** [`crates/macro-support/LICENSE-MIT`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/macro-support/LICENSE-MIT); [`crates/macro-support/LICENSE-APACHE`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/macro-support/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 068. `pkg:cargo/wasm-bindgen-shared@0.2.130`

- **SBOM component:** `wasm-bindgen-shared@0.2.130` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3b1f9c3798725016c6ee5f2f57869ec0831e8bbc0ab0310a86e787e97f41389e`
- **Upstream release:** [`wasm-bindgen/wasm-bindgen` @ `0.2.130`](https://github.com/wasm-bindgen/wasm-bindgen/tree/0.2.130)
- **Exact package manifest:** [`crates/shared/Cargo.toml`](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.130/crates/shared/Cargo.toml)
- **Upstream license file(s):** [`crates/shared/LICENSE-MIT`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/shared/LICENSE-MIT); [`crates/shared/LICENSE-APACHE`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/shared/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 069. `pkg:cargo/js-sys@0.3.107`

- **SBOM component:** `js-sys@0.3.107` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `8dc09d2154098bbf4ef54eab6b117a3c24cbbffe94046b16ee6d6d4510584d3a`
- **Upstream release:** [`wasm-bindgen/wasm-bindgen` @ `0.2.130`](https://github.com/wasm-bindgen/wasm-bindgen/tree/0.2.130)
- **Exact package manifest:** [`crates/js-sys/Cargo.toml`](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.130/crates/js-sys/Cargo.toml)
- **Upstream license file(s):** [`crates/js-sys/LICENSE-MIT`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/js-sys/LICENSE-MIT); [`crates/js-sys/LICENSE-APACHE`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/js-sys/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 070. `pkg:cargo/web-sys@0.3.107`

- **SBOM component:** `web-sys@0.3.107` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `d7d179596ff5ec0f6de4db64d54011bde6289cc49603d3a6e4ce3f329207ab88`
- **Upstream release:** [`wasm-bindgen/wasm-bindgen` @ `0.2.130`](https://github.com/wasm-bindgen/wasm-bindgen/tree/0.2.130)
- **Exact package manifest:** [`crates/web-sys/Cargo.toml`](https://github.com/wasm-bindgen/wasm-bindgen/blob/0.2.130/crates/web-sys/Cargo.toml)
- **Upstream license file(s):** [`crates/web-sys/LICENSE-MIT`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/web-sys/LICENSE-MIT); [`crates/web-sys/LICENSE-APACHE`](https://raw.githubusercontent.com/wasm-bindgen/wasm-bindgen/0.2.130/crates/web-sys/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 071. `pkg:cargo/regex@1.13.2`

- **SBOM component:** `regex@1.13.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `9807af0e638c12e753aa1b4e601791bf2a8f71274023c8bbeec12fc149950857`
- **Upstream release:** [`rust-lang/regex` @ `1.13.2`](https://github.com/rust-lang/regex/tree/1.13.2)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/rust-lang/regex/blob/1.13.2/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/regex/1.13.2/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/regex/1.13.2/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 072. `pkg:cargo/regex-automata@0.4.19`

- **SBOM component:** `regex-automata@0.4.19` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `41d60ef07df457506a0a1a2073112eb4aae5733dbd2813c3da77d1b0fd441158`
- **Upstream release:** [`rust-lang/regex` @ `1.13.2`](https://github.com/rust-lang/regex/tree/1.13.2)
- **Exact package manifest:** [`regex-automata/Cargo.toml`](https://github.com/rust-lang/regex/blob/1.13.2/regex-automata/Cargo.toml)
- **Upstream license file(s):** [`regex-automata/LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/regex/1.13.2/regex-automata/LICENSE-MIT); [`regex-automata/LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/regex/1.13.2/regex-automata/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 073. `pkg:cargo/regex-syntax@0.8.12`

- **SBOM component:** `regex-syntax@0.8.12` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `d902046e6a28a1e4c3cab97258a0ce11e994903f01c2d97a9447a0b3df85f4f6`
- **Upstream release:** [`rust-lang/regex` @ `1.13.2`](https://github.com/rust-lang/regex/tree/1.13.2)
- **Exact package manifest:** [`regex-syntax/Cargo.toml`](https://github.com/rust-lang/regex/blob/1.13.2/regex-syntax/Cargo.toml)
- **Upstream license file(s):** [`regex-syntax/LICENSE-MIT`](https://raw.githubusercontent.com/rust-lang/regex/1.13.2/regex-syntax/LICENSE-MIT); [`regex-syntax/LICENSE-APACHE`](https://raw.githubusercontent.com/rust-lang/regex/1.13.2/regex-syntax/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 074. `pkg:cargo/markup5ever@0.40.0`

- **SBOM component:** `markup5ever@0.40.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `0ab3dc68ac4a0f5719e560136778c1ee716e296030d75dbd4484e37e39e3a842`
- **Upstream release:** [`servo/html5ever` @ `markup5ever-v0.40.0`](https://github.com/servo/html5ever/tree/markup5ever-v0.40.0)
- **Exact package manifest:** [`markup5ever/Cargo.toml`](https://github.com/servo/html5ever/blob/markup5ever-v0.40.0/markup5ever/Cargo.toml)
- **Workspace metadata:** [root `Cargo.toml`](https://github.com/servo/html5ever/blob/markup5ever-v0.40.0/Cargo.toml)
- **Upstream license file(s):** [`markup5ever/LICENSE-MIT`](https://raw.githubusercontent.com/servo/html5ever/markup5ever-v0.40.0/markup5ever/LICENSE-MIT); [`markup5ever/LICENSE-APACHE`](https://raw.githubusercontent.com/servo/html5ever/markup5ever-v0.40.0/markup5ever/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 075. `pkg:cargo/tendril@0.5.1`

- **SBOM component:** `tendril@0.5.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `5fed54709c5b3a53d09bb1c113ea4f5ceafd1e772ddcb0030a82e1d56c087b08`
- **Upstream release:** [`servo/html5ever` @ `html5ever-v0.40.1`](https://github.com/servo/html5ever/tree/html5ever-v0.40.1)
- **Exact package manifest:** [`tendril/Cargo.toml`](https://github.com/servo/html5ever/blob/html5ever-v0.40.1/tendril/Cargo.toml)
- **Workspace metadata:** [root `Cargo.toml`](https://github.com/servo/html5ever/blob/html5ever-v0.40.1/Cargo.toml)
- **Upstream license file(s):** [`tendril/LICENSE-MIT`](https://raw.githubusercontent.com/servo/html5ever/html5ever-v0.40.1/tendril/LICENSE-MIT); [`tendril/LICENSE-APACHE`](https://raw.githubusercontent.com/servo/html5ever/html5ever-v0.40.1/tendril/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 076. `pkg:cargo/web_atoms@0.3.0`

- **SBOM component:** `web_atoms@0.3.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `7572660c8890448ba236b7376f27e389c6a7e1c70195622faced601f855c0ada`
- **Upstream release:** [`servo/html5ever` @ `html5ever-v0.40.1`](https://github.com/servo/html5ever/tree/html5ever-v0.40.1)
- **Exact package manifest:** [`web_atoms/Cargo.toml`](https://github.com/servo/html5ever/blob/html5ever-v0.40.1/web_atoms/Cargo.toml)
- **Workspace metadata:** [root `Cargo.toml`](https://github.com/servo/html5ever/blob/html5ever-v0.40.1/Cargo.toml)
- **Upstream license file(s):** [`web_atoms/LICENSE-MIT`](https://raw.githubusercontent.com/servo/html5ever/html5ever-v0.40.1/web_atoms/LICENSE-MIT); [`web_atoms/LICENSE-APACHE`](https://raw.githubusercontent.com/servo/html5ever/html5ever-v0.40.1/web_atoms/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 077. `pkg:cargo/string_cache_codegen@0.11.2`

- **SBOM component:** `string_cache_codegen@0.11.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `928dcdf75e47626b3617a976ec205d9f057584c371c1f23b782129268d0e6edc`
- **Upstream release:** [`servo/string-cache` @ `string_cache_codegen-v0.11.2`](https://github.com/servo/string-cache/tree/string_cache_codegen-v0.11.2)
- **Exact package manifest:** [`string-cache-codegen/Cargo.toml`](https://github.com/servo/string-cache/blob/string_cache_codegen-v0.11.2/string-cache-codegen/Cargo.toml)
- **Upstream license file(s):** [`string-cache-codegen/LICENSE-MIT`](https://raw.githubusercontent.com/servo/string-cache/string_cache_codegen-v0.11.2/string-cache-codegen/LICENSE-MIT); [`string-cache-codegen/LICENSE-APACHE`](https://raw.githubusercontent.com/servo/string-cache/string_cache_codegen-v0.11.2/string-cache-codegen/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 078. `pkg:cargo/toml@1.2.3%2Bspec-1.1.0`

- **SBOM component:** `toml@1.2.3+spec-1.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `26b1f26e9485c1fa43ee89fe76e9f3fb9e2e52bb227f8594b4d687496b83d073`
- **Upstream release:** [`toml-rs/toml` @ `toml-v1.2.3`](https://github.com/toml-rs/toml/tree/toml-v1.2.3)
- **Exact package manifest:** [`crates/toml/Cargo.toml`](https://github.com/toml-rs/toml/blob/toml-v1.2.3/crates/toml/Cargo.toml)
- **Upstream license file(s):** [`crates/toml/LICENSE-MIT`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml/LICENSE-MIT); [`crates/toml/LICENSE-APACHE`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 079. `pkg:cargo/toml_datetime@1.1.3%2Bspec-1.1.0`

- **SBOM component:** `toml_datetime@1.1.3+spec-1.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `173f25c883cd2176a2d8212155638c0a60d484a9d84546d270866f40f56b6e49`
- **Upstream release:** [`toml-rs/toml` @ `toml-v1.2.3`](https://github.com/toml-rs/toml/tree/toml-v1.2.3)
- **Exact package manifest:** [`crates/toml_datetime/Cargo.toml`](https://github.com/toml-rs/toml/blob/toml-v1.2.3/crates/toml_datetime/Cargo.toml)
- **Upstream license file(s):** [`crates/toml_datetime/LICENSE-MIT`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_datetime/LICENSE-MIT); [`crates/toml_datetime/LICENSE-APACHE`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_datetime/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 080. `pkg:cargo/toml_edit@0.25.21%2Bspec-1.1.0`

- **SBOM component:** `toml_edit@0.25.21+spec-1.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `88497dab46de5bf343ec66b05c251e48c6213f3e9170c70a70a823f7abe886a4`
- **Upstream release:** [`toml-rs/toml` @ `toml-v1.2.3`](https://github.com/toml-rs/toml/tree/toml-v1.2.3)
- **Exact package manifest:** [`crates/toml_edit/Cargo.toml`](https://github.com/toml-rs/toml/blob/toml-v1.2.3/crates/toml_edit/Cargo.toml)
- **Upstream license file(s):** [`crates/toml_edit/LICENSE-MIT`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_edit/LICENSE-MIT); [`crates/toml_edit/LICENSE-APACHE`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_edit/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 081. `pkg:cargo/toml_parser@1.1.7%2Bspec-1.1.0`

- **SBOM component:** `toml_parser@1.1.7+spec-1.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `0bb28d6e049a9766c3bd91a8326e6179f5b132dec87906bb97018ef7a2f3431a`
- **Upstream release:** [`toml-rs/toml` @ `toml-v1.2.3`](https://github.com/toml-rs/toml/tree/toml-v1.2.3)
- **Exact package manifest:** [`crates/toml_parser/Cargo.toml`](https://github.com/toml-rs/toml/blob/toml-v1.2.3/crates/toml_parser/Cargo.toml)
- **Upstream license file(s):** [`crates/toml_parser/LICENSE-MIT`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_parser/LICENSE-MIT); [`crates/toml_parser/LICENSE-APACHE`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_parser/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 082. `pkg:cargo/toml_writer@1.2.0%2Bspec-1.1.0`

- **SBOM component:** `toml_writer@1.2.0+spec-1.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `009dbb7700f11c55ef83aebbe4c0e9cf1f1ac0844bd8d6f00dc38f302026e13a`
- **Upstream release:** [`toml-rs/toml` @ `toml-v1.2.3`](https://github.com/toml-rs/toml/tree/toml-v1.2.3)
- **Exact package manifest:** [`crates/toml_writer/Cargo.toml`](https://github.com/toml-rs/toml/blob/toml-v1.2.3/crates/toml_writer/Cargo.toml)
- **Upstream license file(s):** [`crates/toml_writer/LICENSE-MIT`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_writer/LICENSE-MIT); [`crates/toml_writer/LICENSE-APACHE`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/toml_writer/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 083. `pkg:cargo/serde_spanned@1.1.3`

- **SBOM component:** `serde_spanned@1.1.3` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `9c187e0a369471c550af028cba56d4f4fa2a489ad28151ae95a4d340a2a8b782`
- **Upstream release:** [`toml-rs/toml` @ `toml-v1.2.3`](https://github.com/toml-rs/toml/tree/toml-v1.2.3)
- **Exact package manifest:** [`crates/serde_spanned/Cargo.toml`](https://github.com/toml-rs/toml/blob/toml-v1.2.3/crates/serde_spanned/Cargo.toml)
- **Upstream license file(s):** [`crates/serde_spanned/LICENSE-MIT`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/serde_spanned/LICENSE-MIT); [`crates/serde_spanned/LICENSE-APACHE`](https://raw.githubusercontent.com/toml-rs/toml/toml-v1.2.3/crates/serde_spanned/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 084. `pkg:cargo/tao@0.38.0`

- **SBOM component:** `tao@0.38.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `018765afffb658648fbdfa825af8f117ceee0499296811802d8359663932e7b7`
- **Upstream release:** [`tauri-apps/tao` @ `tao-v0.38.0`](https://github.com/tauri-apps/tao/tree/tao-v0.38.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tauri-apps/tao/blob/tao-v0.38.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/tauri-apps/tao/tao-v0.38.0/LICENSE)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 085. `pkg:cargo/tao-macros@0.1.4`

- **SBOM component:** `tao-macros@0.1.4` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `5f7eeb6d99155545da6150a1795945f16ac9c178deb2a5f2e74d776107bd5849`
- **Upstream release:** [`tauri-apps/tao` @ `tao-v0.38.0`](https://github.com/tauri-apps/tao/tree/tao-v0.38.0)
- **Exact package manifest:** [`tao-macros/Cargo.toml`](https://github.com/tauri-apps/tao/blob/tao-v0.38.0/tao-macros/Cargo.toml)
- **Upstream license file(s):** [`tao-macros/LICENSE-APACHE`](https://raw.githubusercontent.com/tauri-apps/tao/tao-v0.38.0/tao-macros/LICENSE-APACHE); [`tao-macros/LICENSE-MIT`](https://raw.githubusercontent.com/tauri-apps/tao/tao-v0.38.0/tao-macros/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 086. `pkg:cargo/muda@0.22.2`

- **SBOM component:** `muda@0.22.2` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Apache-2.0 OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `3e7609cfd65ff44fcff6158e8213370778297a978c1bc0633be63a79b8900a73`
- **Upstream release:** [`tauri-apps/muda` @ `muda-v0.22.2`](https://github.com/tauri-apps/muda/tree/muda-v0.22.2)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tauri-apps/muda/blob/muda-v0.22.2/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/tauri-apps/muda/muda-v0.22.2/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/tauri-apps/muda/muda-v0.22.2/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 087. `pkg:cargo/javascriptcore-rs@2.1.0`

- **SBOM component:** `javascriptcore-rs@2.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `7481d6ae0ba570cd25ac36481911395bb00715859d520da3444ad77c08762baa`
- **Upstream release:** [`tauri-apps/javascriptcore-rs` @ `javascriptcore-rs-v2.1.0`](https://github.com/tauri-apps/javascriptcore-rs/tree/javascriptcore-rs-v2.1.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tauri-apps/javascriptcore-rs/blob/javascriptcore-rs-v2.1.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/tauri-apps/javascriptcore-rs/javascriptcore-rs-v2.1.0/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 088. `pkg:cargo/javascriptcore-rs-sys@2.1.0`

- **SBOM component:** `javascriptcore-rs-sys@2.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `a6d0ad3598dd4db3a85224e1447764b62f3762c9298892474a2cf3ccd1cd11ff`
- **Upstream release:** [`tauri-apps/javascriptcore-rs` @ `javascriptcore-rs-v2.1.0`](https://github.com/tauri-apps/javascriptcore-rs/tree/javascriptcore-rs-v2.1.0)
- **Exact package manifest:** [`sys/Cargo.toml`](https://github.com/tauri-apps/javascriptcore-rs/blob/javascriptcore-rs-v2.1.0/sys/Cargo.toml)
- **Upstream license file(s):** [`sys/LICENSE`](https://raw.githubusercontent.com/tauri-apps/javascriptcore-rs/javascriptcore-rs-v2.1.0/sys/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 089. `pkg:cargo/webkit2gtk@3.1.0`

- **SBOM component:** `webkit2gtk@3.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `96c626604de3cf25b809e97bdb771509428fbfa6f0b9ed45ef2e8eacedeee3c8`
- **Upstream release:** [`tauri-apps/webkit2gtk-rs` @ `webkit2gtk-rs-v3.1.0`](https://github.com/tauri-apps/webkit2gtk-rs/tree/webkit2gtk-rs-v3.1.0)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/tauri-apps/webkit2gtk-rs/blob/webkit2gtk-rs-v3.1.0/Cargo.toml)
- **Upstream license file(s):** [`LICENSE`](https://raw.githubusercontent.com/tauri-apps/webkit2gtk-rs/webkit2gtk-rs-v3.1.0/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 090. `pkg:cargo/webkit2gtk-sys@3.1.0`

- **SBOM component:** `webkit2gtk-sys@3.1.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `99707dd86d56ab2cc7a35b083220067d28f293194f349df3afc92427f230a95b`
- **Upstream release:** [`tauri-apps/webkit2gtk-rs` @ `webkit2gtk-rs-v3.1.0`](https://github.com/tauri-apps/webkit2gtk-rs/tree/webkit2gtk-rs-v3.1.0)
- **Exact package manifest:** [`sys/Cargo.toml`](https://github.com/tauri-apps/webkit2gtk-rs/blob/webkit2gtk-rs-v3.1.0/sys/Cargo.toml)
- **Upstream license file(s):** [`sys/LICENSE`](https://raw.githubusercontent.com/tauri-apps/webkit2gtk-rs/webkit2gtk-rs-v3.1.0/sys/LICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 091. `pkg:cargo/rustls-platform-verifier@0.7.1`

- **SBOM component:** `rustls-platform-verifier@0.7.1` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `1167586491e2b18b8bfbb293e8180ec17c201c4f076d7cb3070ca964e7598f98`
- **Upstream release:** [`rustls/rustls-platform-verifier` @ `v/0.7.1`](https://github.com/rustls/rustls-platform-verifier/tree/v/0.7.1)
- **Exact package manifest:** [`rustls-platform-verifier/Cargo.toml`](https://github.com/rustls/rustls-platform-verifier/blob/v/0.7.1/rustls-platform-verifier/Cargo.toml)
- **Upstream license file(s):** [`rustls-platform-verifier/LICENSE-MIT`](https://raw.githubusercontent.com/rustls/rustls-platform-verifier/v/0.7.1/rustls-platform-verifier/LICENSE-MIT); [`rustls-platform-verifier/LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/rustls-platform-verifier/v/0.7.1/rustls-platform-verifier/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 092. `pkg:cargo/rustls-platform-verifier-android@0.2.0`

- **SBOM component:** `rustls-platform-verifier-android@0.2.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `eec689c0bc40ff2458a5977b6619cb718087084a18e02a131c599b62d05e1a5f`
- **Upstream release:** [`rustls/rustls-platform-verifier` @ `v/0.7.1`](https://github.com/rustls/rustls-platform-verifier/tree/v/0.7.1)
- **Exact package manifest:** [`android-release-support/Cargo.toml`](https://github.com/rustls/rustls-platform-verifier/blob/v/0.7.1/android-release-support/Cargo.toml)
- **Upstream license file(s):** [`android-release-support/LICENSE-MIT`](https://raw.githubusercontent.com/rustls/rustls-platform-verifier/v/0.7.1/android-release-support/LICENSE-MIT); [`android-release-support/LICENSE-APACHE`](https://raw.githubusercontent.com/rustls/rustls-platform-verifier/v/0.7.1/android-release-support/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 093. `pkg:cargo/ndk@0.9.0`

- **SBOM component:** `ndk@0.9.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `c3f42e7bbe13d351b6bead8286a43aac9534b82bd3cc43e47037f012ebfd62d4`
- **Upstream release:** [`rust-mobile/ndk` @ `ndk-0.9.0`](https://github.com/rust-mobile/ndk/tree/ndk-0.9.0)
- **Exact package manifest:** [`ndk/Cargo.toml`](https://github.com/rust-mobile/ndk/blob/ndk-0.9.0/ndk/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-mobile/ndk/ndk-0.9.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-mobile/ndk/ndk-0.9.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 094. `pkg:cargo/ndk-sys@0.6.0%2B11769913`

- **SBOM component:** `ndk-sys@0.6.0+11769913` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `ee6cda3051665f1fb8d9e08fc35c96d5a244fb1be711a03b71118828afc9a873`
- **Upstream release:** [`rust-mobile/ndk` @ `ndk-sys-0.6.0`](https://github.com/rust-mobile/ndk/tree/ndk-sys-0.6.0)
- **Exact package manifest:** [`ndk-sys/Cargo.toml`](https://github.com/rust-mobile/ndk/blob/ndk-sys-0.6.0/ndk-sys/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/rust-mobile/ndk/ndk-sys-0.6.0/LICENSE-MIT); [`LICENSE-APACHE`](https://raw.githubusercontent.com/rust-mobile/ndk/ndk-sys-0.6.0/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 095. `pkg:cargo/winapi@0.3.9`

- **SBOM component:** `winapi@0.3.9` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT/Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `5c839a674fcd7a98952e593242ea400abe93992746761e38641405d28b00f419`
- **Upstream release:** [`retep998/winapi-rs` @ `0.3.9`](https://github.com/retep998/winapi-rs/tree/0.3.9)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/retep998/winapi-rs/blob/0.3.9/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-APACHE`](https://raw.githubusercontent.com/retep998/winapi-rs/0.3.9/LICENSE-APACHE); [`LICENSE-MIT`](https://raw.githubusercontent.com/retep998/winapi-rs/0.3.9/LICENSE-MIT)
- **Archived canonical SPDX text(s):** [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt); [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt)

### 096. `pkg:cargo/winapi-util@0.1.11`

- **SBOM component:** `winapi-util@0.1.11` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Unlicense OR MIT` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `c2a7b1c03c876122aa43f3020e6c3c3ee5c05081c9a00739faf7503aeba10d22`
- **Upstream release:** [`BurntSushi/winapi-util` @ `0.1.11`](https://github.com/BurntSushi/winapi-util/tree/0.1.11)
- **Exact package manifest:** [`Cargo.toml`](https://github.com/BurntSushi/winapi-util/blob/0.1.11/Cargo.toml)
- **Upstream license file(s):** [`LICENSE-MIT`](https://raw.githubusercontent.com/BurntSushi/winapi-util/0.1.11/LICENSE-MIT); [`UNLICENSE`](https://raw.githubusercontent.com/BurntSushi/winapi-util/0.1.11/UNLICENSE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Unlicense`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Unlicense-LICENSE-SPDX-3.29.0.txt)

### 097. `pkg:cargo/zlib-rs@0.6.9`

- **SBOM component:** `zlib-rs@0.6.9` in `desktop-rust.cdx.json`
- **SBOM license expression:** `Zlib` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `aa76918995d776d9dd34d371030be228d021137449771493d56e29f77e4148ac`
- **Upstream release:** [`trifectatechfoundation/zlib-rs` @ `v0.6.9`](https://github.com/trifectatechfoundation/zlib-rs/tree/v0.6.9)
- **Exact package manifest:** [`zlib-rs/Cargo.toml`](https://github.com/trifectatechfoundation/zlib-rs/blob/v0.6.9/zlib-rs/Cargo.toml)
- **Workspace metadata:** [root `Cargo.toml`](https://github.com/trifectatechfoundation/zlib-rs/blob/v0.6.9/Cargo.toml)
- **Upstream license file(s):** [`zlib-rs/LICENSE`](https://raw.githubusercontent.com/trifectatechfoundation/zlib-rs/v0.6.9/zlib-rs/LICENSE)
- **Archived canonical SPDX text(s):** [`Zlib`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Zlib-LICENSE-SPDX.txt)

### 098. `pkg:cargo/system-configuration@0.8.0`

- **SBOM component:** `system-configuration@0.8.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `501336eb7ba9e417300a6a0fa985721065467aa83a6dcf0422a8e43e4c0328fa`
- **Upstream release:** [`mullvad/system-configuration-rs` @ `v0.8.0`](https://github.com/mullvad/system-configuration-rs/tree/v0.8.0)
- **Exact package manifest:** [`system-configuration/Cargo.toml`](https://github.com/mullvad/system-configuration-rs/blob/v0.8.0/system-configuration/Cargo.toml)
- **Upstream license file(s):** [`system-configuration/LICENSE-MIT`](https://raw.githubusercontent.com/mullvad/system-configuration-rs/v0.8.0/system-configuration/LICENSE-MIT); [`system-configuration/LICENSE-APACHE`](https://raw.githubusercontent.com/mullvad/system-configuration-rs/v0.8.0/system-configuration/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 099. `pkg:cargo/system-configuration-sys@0.6.0`

- **SBOM component:** `system-configuration-sys@0.6.0` in `desktop-rust.cdx.json`
- **SBOM license expression:** `MIT OR Apache-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `8e1d1b10ced5ca923a1fcb8d03e96b8d3268065d724548c0211415ff6ac6bac4`
- **Upstream release:** [`mullvad/system-configuration-rs` @ `v0.8.0`](https://github.com/mullvad/system-configuration-rs/tree/v0.8.0)
- **Exact package manifest:** [`system-configuration-sys/Cargo.toml`](https://github.com/mullvad/system-configuration-rs/blob/v0.8.0/system-configuration-sys/Cargo.toml)
- **Upstream license file(s):** [`system-configuration-sys/LICENSE-MIT`](https://raw.githubusercontent.com/mullvad/system-configuration-rs/v0.8.0/system-configuration-sys/LICENSE-MIT); [`system-configuration-sys/LICENSE-APACHE`](https://raw.githubusercontent.com/mullvad/system-configuration-rs/v0.8.0/system-configuration-sys/LICENSE-APACHE)
- **Archived canonical SPDX text(s):** [`MIT`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/MIT-LICENSE-SPDX.txt); [`Apache-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

### 100. `pkg:cargo/webpki-root-certs@1.0.12`

- **SBOM component:** `webpki-root-certs@1.0.12` in `desktop-rust.cdx.json`
- **SBOM license expression:** `CDLA-Permissive-2.0` (preserved exactly; no normalization or inferred SPDX expression)
- **Dependency kind:** `runtime`
- **SBOM artifact SHA-256:** `293198dcebfb821155b5092ab94b5a82ff180eddd7241df3bd6e66a4ffd1a585`
- **Upstream release:** [`rustls/webpki-roots` @ `v/1.0.12`](https://github.com/rustls/webpki-roots/tree/v/1.0.12)
- **Exact package manifest:** [`webpki-root-certs/Cargo.toml`](https://github.com/rustls/webpki-roots/blob/v/1.0.12/webpki-root-certs/Cargo.toml)
- **Upstream license file(s):** [`webpki-root-certs/LICENSE`](https://raw.githubusercontent.com/rustls/webpki-roots/v/1.0.12/webpki-root-certs/LICENSE)
- **Archived canonical SPDX text(s):** [`CDLA-Permissive-2.0`](https://github.com/micronizationlab/glafira-open-source/blob/docs/licenses-cargo-next-100-2026-12-16/docs/licenses/upstream/CDLA-Permissive-2.0-LICENSE-SPDX-3.29.0.txt)


