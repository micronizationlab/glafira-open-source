# Tauri community plugin source catalogue

This catalogue mirrors the **51 Community Plugins** entries in the Tauri v2 Features & Recipes page and adds four entries for the official v2 plugins workspace (Store, Window State, Updater and the full workspace discovery root). Two legacy window-vibrancy/window-shadows entries remain excluded.

Source list is pinned to the Awesome Tauri README commit `2a41f1cf3f8fd8f163e129fe2ee5233b643d0ee2`. There are 55 total entries across 49 unique public repository roots (48 community roots plus the official plugins-workspace monorepo). Monorepo package subpaths are retained for each plugin entry.

Trusted push-to-main acquisition and manual dispatch use HTTPS-only Git metadata/archive operations through the owner-approved proxy. They require the GLAFIRA_APPROVED_HTTPS_PROXY secret and fail closed without it. Pull-request CI runs local tests only. A trusted acquisition resolves exact default branches and commit SHAs, archives repository trees without initializing submodules, records SHA-256 and size, and extracts bounded license/notice/build metadata. GitHub SPDX metadata is captured where available; non-GitHub sources remain UNKNOWN unless license files are found. The workflow publishes inventory plus extracted metadata-only files (license/NOTICE and build/lock manifests). It retains up to 200 license/NOTICE files and 400 manifest/readme files per repository, reports candidate counts and truncation, and prioritizes root/first-level manifests before deep vendored notices. Full source archive bytes remain ephemeral pending exact license review.

No package manager, build script, container, binary or plugin code is executed. No plugin is installed or linked to GLAFIRA runtime.

Git archive creation is wall-clock bounded, size capped, avoids stderr pipe deadlocks, and rejects repositories whose .gitattributes export-ignore/export-subst rules would alter the pinned tree. API bearer credentials are restricted to api.github.com and cross-origin redirects are rejected.

Package subpaths are checked against the exact pinned Git commit before an entry is reported as acquired. Manual acquisition requires an owner-approved http:// CONNECT proxy endpoint without embedded credentials; unsupported https:// proxy URLs fail closed.
