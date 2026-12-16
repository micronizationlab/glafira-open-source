# Version-pinned upstream Cargo license evidence — Windows target batch 01

Date: 2026-12-16
Repository: `micronizationlab/glafira-open-source`
SBOM evidence register: `docs/dependencies/sbom-notice-evidence.csv`

## Shared source and license evidence

The exact package metadata is corroborated by the versioned `Cargo.Bazel.lock` snapshot at [chromiumos/third_party/adhd commit 9a118829](https://chromium.googlesource.com/chromiumos/third_party/adhd/+/9a1188292feea4599b479191b7bbb124ad5f634f/Cargo.Bazel.lock). It records each 0.42.2 package name, registry source, SHA-256 checksum, and `MIT OR Apache-2.0` license expression. The packages identify Microsoft [windows-rs](https://github.com/microsoft/windows-rs) as their upstream repository.

The complete standardized license texts are attached through the canonical SPDX copies already in this repository:
- [MIT](../licenses/upstream/MIT-LICENSE-SPDX.txt)
- [Apache-2.0](../licenses/upstream/Apache-2.0-LICENSE-SPDX-3.29.0.txt)

## Verified packages and exact registry checksums

| PURL | SHA-256 |
|---|---|
| `pkg:cargo/windows-targets@0.42.2` | `8e5180c00cd44c9b1c88adb3693291f1cd93605ded80c250a75d472756b4d071` |
| `pkg:cargo/windows_aarch64_gnullvm@0.42.2` | `597a5118570b68bc08d8d59125332c54f1ba9d9adeedeef5b99b02ba2b0698f8` |
| `pkg:cargo/windows_aarch64_msvc@0.42.2` | `e08e8864a60f06ef0d0ff4ba04124db8b0fb3be5776a5cd47641e942e58c4d43` |
| `pkg:cargo/windows_i686_gnu@0.42.2` | `c61d927d8da41da96a81f029489353e68739737d3beca43145c8afec9a31a84f` |
| `pkg:cargo/windows_i686_msvc@0.42.2` | `44d840b6ec649f480a41c8d80f9c65108b92d89345dd94027bfe06ac444d1060` |
| `pkg:cargo/windows_x86_64_gnu@0.42.2` | `8de912b8b8feb55c064867cf047dda097f92d51efad5b491dfb98f6bbb70cb36` |
| `pkg:cargo/windows_x86_64_gnullvm@0.42.2` | `26d41b46a36d453748aedef1486d5c7a85db22e56aff34643984ea85514e94a3` |
| `pkg:cargo/windows_x86_64_msvc@0.42.2` | `9aec5da331524158c6d1a4ac0ab1541149c0b9505fde06423b02f5ef0106b9f0` |

The exact versioned metadata also records the package source as crates.io and the common upstream repository as Microsoft windows-rs. The SPDX alternatives are preserved unchanged.

## Scope boundary

Only these eight pending Cargo evidence rows are updated. No dependency, lockfile, application code, workflow, CI policy, or SPDX expression is changed.
