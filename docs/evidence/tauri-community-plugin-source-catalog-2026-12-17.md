# Tauri community plugin source acquisition

**Date:** 2026-12-17
**Governing issue:** #1093
**Source catalogue:** `tauri-apps/awesome-tauri` README at commit `2a41f1cf3f8fd8f163e129fe2ee5233b643d0ee2`.
**Scope:** 51 Community Plugins entries, 48 unique repository roots.

The catalog preserves every displayed name, description, source URL, Tauri version marker and monorepo package subpath. Manual acquisition downloads each unique public HTTPS Git repository once through the owner-approved proxy, resolves and pins its default branch/commit, archives the tree only when no export-ignore/export-subst transformation can alter it, computes SHA-256 and size, and extracts bounded license/notice/build metadata. GitHub repositories also receive SPDX and repository metadata from the GitHub API. GitLab/Codeberg/Forgejo sources are acquired via Git without inferring SPDX. Pull-request CI runs local tests only.

A missing SPDX identifier and missing license files are explicitly recorded as UNKNOWN. SPDX metadata and license-file presence are recorded as unreviewed evidence, not approval. Only the small inventory JSON is published; source archives remain ephemeral pending exact license and intended redistribution review.

No package is installed, compiled or executed. No Tauri application, Android client, Mother Core, Bridge, identity or permission is modified.

## Security and publication safeguards

- Manual acquisition requires the GLAFIRA_APPROVED_HTTPS_PROXY secret and fails closed without it.
- GitHub API bearer credentials are sent only to api.github.com; cross-origin redirects are rejected.
- Git archive creation is wall-clock bounded, size capped and does not read from a blocking stderr pipe. Repositories with export-ignore/export-subst rules are rejected to avoid a digest for a modified tree.
- Metadata scanning has member-count, decompressed-byte, license-file and metadata-file limits.
- The earlier source-cache artifact (run 50188362356; artifact 17179105466; SHA-256 d990955bdc15e797e4d4067091813a341237f66ab976946032e1da019970980d) predates these safeguards and included nine UNKNOWN-license repositories. It is historical evidence only and is not treated as license-cleared distribution.

- Every non-empty monorepo package_subpath is checked against the exact pinned Git tree using git cat-file; missing or unsafe paths fail acquisition.
- Proxy transport accepts only an owner-approved http:// CONNECT endpoint without embedded credentials. urllib cannot provide TLS-to-proxy in this implementation, so https:// proxy URLs are rejected and NO_PROXY bypasses are cleared.

## Initial inventory license distribution (unreviewed)

The historical first acquisition covered 51 catalog entries across 48 unique repositories, with no download failures. GitHub API metadata reported: 27 MIT, 9 Apache-2.0, 1 AGPL-3.0, 2 NOASSERTION and 9 UNKNOWN (no SPDX/no license file detected by that initial run). The AGPL-3.0 candidate is DraviaVemal/tauri-remote-ui. The NOASSERTION candidates are cyberlife-coder/VelesDB and deid84/tauri-plugin-serialport. The UNKNOWN set includes tauri-plugin-js, tauri-plugin-libsql, tauri-plugin-tracing, tauri-plugin-mqtt, tauri-plugin-tcp, tauri-plugin-udp, tauri-plugin-drpc, sentry-tauri and keep-screen-on.

These are discovery classifications, not legal approvals. Even MIT/Apache entries still require exact revision license/NOTICE review. AGPL and UNKNOWN/NOASSERTION entries are not runtime candidates until an explicit license decision is recorded. The initial source-cache artifact remains historical; future workflow runs publish inventory only.

## Exact license pre-screen of notable candidates

The historical archive also contained the exact root license texts for selected entries:

- `tauri-plugin-serialport` (commit `092696142dc9fe01a5704912dd295d009bc1c704`): both LICENSE-MIT and LICENSE-APACHE are present; the project is dual MIT OR Apache-2.0. This is a permissive candidate, but runtime adoption still needs exact commit re-acquisition through the approved proxy, dependency/security review and confirmation that the Desktop serial-port capability is required.
- `VelesDB` (commit `ca822f969ffda0caf01d2fc58d70779569ec7232`): root LICENSE is “VelesDB Core License 1.0”, a custom source-available license based on ELv2, not an OSI license. It restricts hosted/managed service access to substantial database features, competitive database/vector-database offerings and paid-feature circumvention; it also requires public-facing attribution. Because GLAFIRA's Mother Core is server-authoritative and may serve device clients, this is not an acceptable default backend candidate. Rejected pending a separate legal and architecture exception.
- `tauri-remote-ui` is AGPL-3.0. It is not an integration candidate under the current project licensing direction without an explicit owner/legal decision and source-disclosure analysis.

The 9 UNKNOWN and 2 NOASSERTION candidates remain blocked from bundling until exact terms are identified. GitHub's NOASSERTION value is not itself a license; in some cases the source tree contains a license file that must be inspected (for example, serialport's dual-license files and VelesDB's custom license).

## Source archive completeness and duplicate analysis (verified 2026-12-18)

The retained historical source-cache artifact `17179105466` was downloaded for structural verification. Its outer ZIP SHA-256 is `d990955bdc15e797e4d4067091813a341237f66ab976946032e1da019970980d` and size is 106,782,541 bytes. The outer ZIP CRC passed. The embedded inventory records 48 unique repositories, zero acquisition errors and 48 downloaded snapshots. For all 48 repository TAR files, the actual byte length and SHA-256 matched the inventory; every TAR was readable through its complete member table. The cache contains 955 metadata files, including 90 extracted license/NOTICE paths and 629 manifest/build-lock paths. This verifies archive completeness and integrity, not legal approval or runtime suitability.

The historical 51-entry source-cache artifact correctly resolves to 48 unique repository roots:
- `inKibra/tauri-plugins` supplies three distinct package subpaths: auth, IAP and OTA.
- `ferreira-tb/tauri-store` supplies two distinct package subpaths: Pinia and Svelte store adapters.
- These are separate packages in monorepos, not duplicate source archives.

The catalogue also contains two different implementations named `tauri-plugin-iap`:
- `Choochmeque/tauri-plugin-iap`: MIT; its catalogue description claims Android, macOS, iOS and Windows support.
- `inKibra/tauri-plugins/packages/tauri-plugin-iap`: repository-level GitHub SPDX is Apache-2.0 and the root archive contains Apache-2.0 and MIT license texts; the exact package `package.json` declares MIT while its Cargo manifest omits a license field. It is described as iOS-only.

These are alternative implementations, not interchangeable packages. Neither is adopted: in-app purchases are not an authorized Stage 1 requirement, and the broader candidate still needs exact package-level license/NOTICE, Android billing API, platform build, security and maintenance review before any future use.

## Nested dependency and license pre-screen (verified 2026-12-18)

The 48 source TAR archives were scanned without executing code. The archive contains 37 repositories with lock data: 35 Cargo.lock files, 12 package-lock.json files, 55 pnpm-lock.yaml files and 4 yarn.lock files (some repositories contain more than one). Across those lockfiles the scan found 7,868 distinct package/version pairs and 3,331 package names; 3,747 package/version pairs recur across more than one repository. This is a discovery-level duplicate map, not a unified GLAFIRA lockfile: upstream example/dev lockfiles must never be copied wholesale into GLAFIRA. Selected components must be re-resolved against the exact GLAFIRA toolchain and lockfiles.

Repository-level GitHub license metadata is not sufficient for nested monorepos:
- 27 repositories report MIT, 9 report Apache-2.0, 1 reports AGPL-3.0, and 11 report NOASSERTION. Nine NOASSERTION repositories have no verified root license: `tauri-plugin-js`, `tauri-plugin-libsql`, `tauri-plugin-tracing`, `tauri-plugin-mqtt`, `tauri-plugin-tcp`, `tauri-plugin-udp`, `tauri-plugin-drpc`, `sentry-tauri` and `tauri-plugin-keep-screen-on`. They remain excluded pending exact package license review.
- `tauri-remote-ui` is AGPL-3.0; exclude.
- `tauri-plugin-drpc` declares GPL-3.0-only in its Cargo package manifest even though the GitHub root metadata is NOASSERTION; exclude.
- `VelesDB` carries a custom VelesDB Core License 1.0 based on Elastic License 2.0, with a no-hosted/managed-service restriction; exclude from GLAFIRA Mother Core/server use.
- `tauri-plugin-serialplugin` declares Apache-2.0 OR MIT for its top-level plugin, but its normal dependency `serial-codec` is separately licensed MPL-2.0. The source repository also contains GPL/LGPL-derived test fixtures; the serial-codec crate's Cargo include list excludes its tests/fixtures from the published crate, but those fixtures must not be redistributed independently without review. Defer this candidate until the MPL and fixture boundaries are approved.
- `tauri-plugin-serialport` is reported as NOASSERTION by GitHub's metadata provider, but its exact Cargo.toml and package.json declare MIT OR Apache-2.0 and the archive contains both license texts. It overlaps functionally with `tauri-plugin-serialplugin`; do not integrate both. It is a possible permissive serial-port alternative, not currently required.
- The two IAP candidates are distinct implementations. Both have MIT-family license evidence, but they are not interchangeable; neither is adopted because in-app purchases are not a Stage 1 requirement.

The manifest scan also found 536 unique direct dependency identifiers. Common shared libraries (Tauri core/API, serde, tokio, React/Vite and their transitive packages) recur across upstream repositories at many different versions. That is expected ecosystem overlap, not permission to add every copy. Every future integration needs a component-level dependency diff, exact lockfile resolution, nested license/NOTICE review and duplicate-function check.

## Adoption disposition

- Adopted only in the separate official Desktop integration PR #1139: official Tauri Store and Window State, with updater pin alignment.
- Excluded: AGPL, GPL and VelesDB Core License candidates.
- Deferred: MPL-bearing serialplugin and all repositories with unresolved root/package license evidence.
- Not required now: payment/IAP, analytics/telemetry, generic networking, libSQL, remote UI, serial/BLE plugins and sample-only repositories.

No candidate from this community catalog is added to GLAFIRA Android, Mother Core or Desktop by this source-only catalog PR.



## Official Tauri workspace added to the acquisition scope

The current catalog now contains 55 entries across 49 unique repositories; the historical archive verified above predates the addition of the official workspace. Four entries map to the official `tauri-apps/plugins-workspace` v2 monorepo: Store 2.5.1, Window State 2.5.1, Updater 2.14.1, and the remaining official plugin workspace for discovery. The workspace root declares `Apache-2.0 OR MIT`, edition 2024 and Rust MSRV 1.94. Exact package manifests confirm Store supports Windows/macOS/Linux/Android/iOS; Window State and Updater declare desktop-only support. The earlier catalog metadata incorrectly marked Window State and Updater as mobile-capable; that has been corrected.

The source-acquisition workflow now runs on a trusted push to main after merge (or manual dispatch), uses the owner-approved HTTPS proxy, and publishes inventory plus extracted metadata-only files for exact license/NOTICE and manifest review. Full source archives remain ephemeral. The next trusted run must verify the 49-repository count and package subpaths; PR Gate alone does not prove source acquisition.


## Metadata coverage controls

The acquisition script now extracts up to 200 license/NOTICE files and 400 manifest/readme files per repository (individual metadata file limit 1 MiB; archive scan limit 10,000 members and 256 MiB uncompressed). Root licenses and root/first-level manifests are prioritized before deep vendored files. The inventory reports eligible candidate counts and explicit license/manifest/overall truncation flags. The next trusted run must be inspected for any `metadata_truncated=true` repository; a cap hit is not a completeness pass.


## Trusted post-merge trigger

The acquisition workflow now uses `pull_request_target: closed` for catalog-related PRs, and acquires only when the PR is merged, targets `main` and originates from the same repository. The acquisition job explicitly checks out `refs/heads/main`; the PR-head tree is never executed with the approved proxy secret. Ordinary pull_request events run local tests only. Regression tests enforce the merged/base/repository guard and trusted checkout.
