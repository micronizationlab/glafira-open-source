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
