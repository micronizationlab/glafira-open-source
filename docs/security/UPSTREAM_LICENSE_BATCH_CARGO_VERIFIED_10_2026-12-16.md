# Version-pinned upstream Cargo license evidence — batch 10

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Verification method

Each crate is bound to an exact release tag. The version and SPDX expression are read from that release's own `Cargo.toml`; every license alternative in the expression is captured from the same release and archived byte-for-byte. The ledger retains the original SPDX expression unchanged.

## Verified crates

### 1. `pkg:cargo/memchr@2.8.4`

- Exact upstream release: [BurntSushi/memchr 2.8.4](https://github.com/BurntSushi/memchr/tree/2.8.4).
- Release tag resolves to commit: `9a179612d1a534ccd33546b9b21b44cc4ab3dfa6`.
- Version and expression: [Cargo.toml](https://github.com/BurntSushi/memchr/blob/2.8.4/Cargo.toml) declares `memchr`, version `2.8.4`, `Unlicense OR MIT`.
- Complete license alternatives from the same tag: [LICENSE-MIT](https://github.com/BurntSushi/memchr/blob/2.8.4/LICENSE-MIT) and [UNLICENSE](https://github.com/BurntSushi/memchr/blob/2.8.4/UNLICENSE).
- Archived exact texts:
  - [memchr-2.8.4-LICENSE-MIT.txt](../licenses/upstream/memchr-2.8.4-LICENSE-MIT.txt)
  - [memchr-2.8.4-UNLICENSE.txt](../licenses/upstream/memchr-2.8.4-UNLICENSE.txt)

### 2. `pkg:cargo/pin-project-lite@0.2.19`

- Exact upstream release: [taiki-e/pin-project-lite v0.2.19](https://github.com/taiki-e/pin-project-lite/tree/v0.2.19).
- Release tag resolves to commit: `84b4841c36fc562b54b8c4be8f31d741cf20dc83`.
- Version and expression: [Cargo.toml](https://github.com/taiki-e/pin-project-lite/blob/v0.2.19/Cargo.toml) declares `pin-project-lite`, version `0.2.19`, `Apache-2.0 OR MIT`.
- Complete license alternatives from the same tag: [LICENSE-APACHE](https://github.com/taiki-e/pin-project-lite/blob/v0.2.19/LICENSE-APACHE) and [LICENSE-MIT](https://github.com/taiki-e/pin-project-lite/blob/v0.2.19/LICENSE-MIT).
- Archived exact texts:
  - [pin-project-lite-0.2.19-LICENSE-APACHE-2.0.txt](../licenses/upstream/pin-project-lite-0.2.19-LICENSE-APACHE-2.0.txt)
  - [pin-project-lite-0.2.19-LICENSE-MIT.txt](../licenses/upstream/pin-project-lite-0.2.19-LICENSE-MIT.txt)

## Scope boundary

Only these two pending Cargo evidence rows and their four exact upstream license-text copies are added. No dependency, lockfile, SBOM input, application code, workflow, CI policy, or license expression is changed. Remaining pending records are untouched.
