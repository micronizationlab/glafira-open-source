# Version-pinned upstream Cargo license evidence — batch 26

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## 1. `pkg:cargo/ident_case@1.0.1`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/ident_case/1.0.1/source/.cargo_vcs_info.json) identifies source commit `bf0d863e3006b40a0d923a81d7b2dd2db1136c2c`.
- Exact source [Cargo.toml](https://github.com/TedDriggs/ident_case/blob/bf0d863e3006b40a0d923a81d7b2dd2db1136c2c/Cargo.toml) declares `MIT/Apache-2.0`.
- The published source tree contains an MIT [LICENSE](https://github.com/TedDriggs/ident_case/blob/bf0d863e3006b40a0d923a81d7b2dd2db1136c2c/LICENSE), archived byte-for-byte. The canonical full Apache-2.0 text is linked from the SPDX copy already in this repository; the report does not claim that a separate Apache file shipped in the crate archive.

## 2. `pkg:cargo/cargo_toml@1.0.1`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/cargo_toml/1.0.1/source/.cargo_vcs_info.json) identifies source commit `57e06c4f4eb702469db46ef1aa144b9d11e63171`.
- Exact normalized [Cargo.toml](https://docs.rs/crate/cargo_toml/1.0.1/source/Cargo.toml) declares version `1.0.1` and `Apache-2.0 OR MIT`; repository is `gitlab.com/lib.rs/cargo_toml`.
- Complete canonical Apache-2.0 and MIT texts are referenced through the SPDX copies already in this repository.

## 3. `pkg:cargo/plist@1.10.5`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/plist/1.10.5/source/.cargo_vcs_info.json) identifies source commit `b98a163129bbbbb428baf635fd5868fa9e3e6080`.
- Exact source [Cargo.toml](https://github.com/ebarnard/rust-plist/blob/b98a163129bbbbb428baf635fd5868fa9e3e6080/Cargo.toml) declares version `1.10.5` and `MIT`.
- Complete upstream [LICENCE](https://github.com/ebarnard/rust-plist/blob/b98a163129bbbbb428baf635fd5868fa9e3e6080/LICENCE) archived byte-for-byte.

## 4. `pkg:cargo/redox_syscall@0.5.18`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/redox_syscall/0.5.18/source/.cargo_vcs_info.json) identifies source commit `15aa8e32ef0f3328dd9d48cc8ca02e148a362069`.
- Exact source manifest: [Cargo.toml.orig](https://docs.rs/crate/redox_syscall/0.5.18/source/Cargo.toml.orig) declares version `0.5.18`, repository `gitlab.redox-os.org/redox-os/syscall`, and `MIT`.
- Complete upstream [LICENSE](https://docs.rs/crate/redox_syscall/0.5.18/source/LICENSE) archived from the exact published source.

## Scope boundary

Only these four pending Cargo evidence rows and their exact or canonical full license-text references are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
