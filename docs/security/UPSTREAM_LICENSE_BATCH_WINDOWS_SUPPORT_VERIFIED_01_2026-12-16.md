# Version-pinned upstream Cargo license evidence — Windows support batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## 1. `pkg:cargo/vswhom-sys@0.1.3`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/vswhom-sys/0.1.3/source/.cargo_vcs_info.json) identifies source commit `086e3af37e81051057257dfde855ed58a777fb0f`.
- Exact source manifest: [Cargo.toml](https://github.com/nabijaczleweli/vswhom-sys.rs/blob/086e3af37e81051057257dfde855ed58a777fb0f/Cargo.toml) declares version `0.1.3` and `MIT`.
- Complete upstream [LICENSE](https://github.com/nabijaczleweli/vswhom-sys.rs/blob/086e3af37e81051057257dfde855ed58a777fb0f/LICENSE) archived as [vswhom-sys-0.1.3-LICENSE-MIT.txt](../licenses/upstream/vswhom-sys-0.1.3-LICENSE-MIT.txt).

## 2. `pkg:cargo/static_vcruntime@3.0.0`

- Exact published-crate provenance: [docs.rs .cargo_vcs_info.json](https://docs.rs/crate/static_vcruntime/3.0.0/source/.cargo_vcs_info.json) identifies source commit `93a57e8d7441031ca685341cb7210f9b9b03e3b6`.
- Exact source manifest: [Cargo.toml](https://github.com/ChrisDenton/static_vcruntime/blob/93a57e8d7441031ca685341cb7210f9b9b03e3b6/Cargo.toml) declares version `3.0.0` and `MIT OR Apache-2.0 OR Zlib`.
- All three license alternatives from the same commit are archived byte-for-byte: [LICENSE-MIT](https://github.com/ChrisDenton/static_vcruntime/blob/93a57e8d7441031ca685341cb7210f9b9b03e3b6/LICENSE-MIT), [LICENSE-APACHE](https://github.com/ChrisDenton/static_vcruntime/blob/93a57e8d7441031ca685341cb7210f9b9b03e3b6/LICENSE-APACHE), and [LICENSE-ZLIB](https://github.com/ChrisDenton/static_vcruntime/blob/93a57e8d7441031ca685341cb7210f9b9b03e3b6/LICENSE-ZLIB).

## Scope boundary

Only these two pending Cargo evidence rows and their four exact upstream license-text copies are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed.
