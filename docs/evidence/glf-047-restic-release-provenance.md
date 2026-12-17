# GLF-BLK-047 — restic 0.20.0 upstream release provenance

- Status: **verified upstream tag candidate; binary artifact not approved or pinned**.
- Governing issue: #896.
- Task contract: `.autonomy/tasks/active/glf-047-restic-release-provenance-001.json`.
- Research date: 2026-12-17.
- Scope: public-source provenance only; no binary download, installation or runtime integration.

## 1. Release identity

The official GitHub `releases/latest` API returned:

| Field | Value |
|---|---|
| Project | `restic/restic` |
| Latest tag | `v0.20.0` |
| Release name | restic 0.20.0 |
| Published | 2026-11-19T12:11:52Z |
| Draft / prerelease | false / false |
| Official release page | https://github.com/restic/restic/releases/tag/v0.20.0 |

The annotated tag object is `6c0695bb831a7daf901cf9aaa357a94ca59eb5de`, pointing to commit `9c88ff768f10c192dc6a87619a65a16374080e33`. The tagger is Alexander Neumann, dated 2026-11-19T11:22:02Z.

GitHub's tag-verification API response reports:
- `verified: true`
- `reason: valid`
- GPG key ID: `91A6868BD3F7A907`
- verified_at: `2026-11-19T11:35:13Z`

This is upstream signed-tag evidence for the source tag and target commit. It is not, by itself, an independent cryptographic verification of every binary release asset.

## 2. Official checksum-verification procedure

The official restic installation documentation instructs users to:
1. obtain the `SHA256SUMS` file from the release;
2. verify `SHA256SUMS` using the detached PGP signature `SHA256SUMS.asc`;
3. compare the selected downloaded binary against the corresponding SHA-256 entry.

The documented signing-key fingerprint is:

`CF8F 18F2 8445 7597 3F79 D4E1 91A6 868B D3F7 A907`

The fingerprint suffix matches the key ID shown in the v0.20.0 signed-tag metadata.

Official procedure and key identity:  
https://github.com/restic/restic/blob/master/doc/020_installation.rst

**Verification limitation:** this research environment could read the public release metadata and the GitHub tag-verification result, but could not download the binary and signed checksum assets for independent local verification. The `SHA256SUMS.asc` signature has therefore **not** been verified here, and no binary digest has been independently recalculated. Do not mark the binary verification gate complete.

## 3. Release asset inventory

GitHub release metadata publishes the following SHA-256 digests. These are recorded as GitHub-provided asset metadata, not as independently recomputed hashes.

| Asset | Size | GitHub-provided SHA-256 |
|---|---:|---|
| `restic_0.20.0_windows_amd64.zip` | 13,944,434 bytes | `bba9061c3dce081701ab353ec8cb73a78be73b71a538aad560f2d1067602b7fe` |
| `restic_0.20.0_linux_amd64.bz2` | 12,639,573 bytes | `0ccd9fa7885074a24603b051e01bf9bd8b5e45d6a1791e9d9887e9e9372107f7` |
| `SHA256SUMS` | 2,503 bytes | `57850f4ec5257e288388f708c9866eea83f9d8a91f103f48408be63af1a709f3` |
| `SHA256SUMS.asc` | 833 bytes | `42ef8ab4c722ecfd2e8b4c0fa16e7626a7907307dc78d0b3c259f8e8f65210c8` |
| `restic-0.20.0.tar.gz` | 24,192,747 bytes | `7def5bbe05e62640f7b030b865b6f304701fd876f7836f5a6a603b56e1f4e30a` |
| `restic-0.20.0.tar.gz.asc` | 833 bytes | `2c4c56d3286f756c7f27d54ca2d8346423beeba2442db863452be53f493bde7` |

Asset download URLs are under:  
https://github.com/restic/restic/releases/download/v0.20.0/

The project has not selected Windows amd64, Linux amd64 or another target platform. These entries are an inventory only, not a deployment choice.

## 4. License provenance

The exact v0.20.0 `LICENSE` file states **BSD 2-Clause License**. Binary redistribution must reproduce the copyright notice, conditions and disclaimer in accompanying documentation/materials.

Source: https://raw.githubusercontent.com/restic/restic/v0.20.0/LICENSE

This records upstream license provenance; it does not replace the project's legal review or add restic to the approved dependency ledger.

## 5. Release-note observations relevant to restore safety

The v0.20.0 release notes include fixes for:
- unsafe ownership fallback when `restore --ownership-by-name` cannot resolve names;
- rejecting duplicate/out-of-order tree nodes that could otherwise allow restore through a symlink outside the target;
- handling truncated key/config files without crashing;
- avoiding deletion of target files when a restore tree cannot be loaded;
- resilience when rolling back a repository v1-to-v2 upgrade.

The release also records Go 1.26.10 as the minimum supported compiler for source builds. Official precompiled binaries are published; this task does not build restic or choose a packaging method.

Release notes: https://github.com/restic/restic/releases/tag/v0.20.0

## 6. Candidate assessment and remaining gate

**Candidate:** restic v0.20.0.

**Evidence established:** current stable release identity; valid GitHub-reported signed annotated tag; signer key ID matches the fingerprint in official installation documentation; official BSD 2-Clause license text; release asset inventory and GitHub-provided SHA-256 metadata.

**Not established:** cryptographic verification of `SHA256SUMS.asc`; independent comparison of a downloaded target-platform binary with its signed checksum; target platform selection; dependency-ledger approval; compatibility testing against GLAFIRA's backup source/restore contract; repository format and upgrade/rollback drill.

Before a binary pin:
1. choose the actual Mother Core backup-host OS/architecture under the separately approved deployment architecture;
2. obtain `SHA256SUMS`, `SHA256SUMS.asc`, the exact target binary and the public key through the approved verification path;
3. verify the signing-key fingerprint independently against the official published fingerprint;
4. verify the detached signature on `SHA256SUMS`;
5. compute the downloaded binary's SHA-256 and compare it with the signed checksum entry;
6. record the exact artifact URL, digest, signature result, key fingerprint, license notice and SBOM/dependency-ledger evidence;
7. only then submit a separate owner-reviewable task to pin the exact artifact and test its repository-format/restore behavior.

## 7. Non-decisions

- No binary was downloaded, installed, executed or built.
- No exact platform artifact is selected or pinned.
- No dependency-ledger, SBOM, manifest, lockfile, runtime code or configuration is changed.
- No repository is initialized and no production backup is started.
- No cloud destination, provider, key-management implementation, database, persistence or authority decision is made.
- The owner-selected local disk + offsite media, owner-held key + offline escrow and retention decisions remain unchanged.

**Exit condition:** upstream signed-tag provenance is recorded, but binary verification remains open. This candidate must not be described as an approved or deployed restic binary.
