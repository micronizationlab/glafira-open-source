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
