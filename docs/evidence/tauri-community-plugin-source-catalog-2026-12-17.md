# Tauri community plugin source acquisition

**Date:** 2026-12-17
**Governing issue:** #1093
**Source catalogue:** `tauri-apps/awesome-tauri` README at commit `2a41f1cf3f8fd8f163e129fe2ee5233b643d0ee2`.
**Scope:** 51 Community Plugins entries, 48 unique repository roots.

The catalog preserves every displayed name, description, source URL, Tauri version marker and monorepo package subpath. CI downloads each unique public HTTPS Git repository once, resolves and pins its default branch/commit, archives the exact tree, computes SHA-256 and size, and extracts license/notice/build manifests. GitHub repositories also receive SPDX and repository metadata from the GitHub API. GitLab/Codeberg/Forgejo sources are acquired via Git without inferring SPDX.

A missing SPDX identifier and missing license files are explicitly recorded as UNKNOWN. The complete source cache and a separate small inventory JSON are uploaded as 90-day artifacts.

No package is installed, compiled or executed. No Tauri application, Android client, Mother Core, Bridge, identity or permission is modified.
