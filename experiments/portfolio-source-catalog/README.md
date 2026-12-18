# Portfolio reusable-block source catalog

This catalog snapshots the current reuse-first shortlist before deciding which components to adopt. It includes agent frameworks, MCP servers, vector stores, policy/security systems, backup/sync, voice engines, observability, UI components, workflow and messaging systems.

## Acquisition

The workflow:
1. Queries each public GitHub repository's current default branch and latest commit SHA.
2. Downloads the exact commit archive from GitHub codeload.
3. Computes SHA-256 for every archive.
4. Records GitHub SPDX/license metadata, default branch, commit provenance, archive size and source URL.
5. Extracts root and first-level license/notice files plus build manifests (Cargo, npm, Python, Go, Maven and Gradle) without executing or installing source code.
6. Publishes the machine-readable inventory plus a metadata-only bundle of extracted LICENSE/NOTICE and build/lock manifests. Full source archive bytes remain in the ephemeral runner until exact license terms and intended redistribution are reviewed and recorded.

Pull requests run only the local regression-test job. Source downloads run only after a trusted push to main or explicit manual dispatch; pull-request events never receive the source-acquisition job or its network egress. The catalog uses a read-only GitHub token and requires GLAFIRA_APPROVED_HTTPS_PROXY (HTTP CONNECT); missing/invalid proxy fails closed and NO_PROXY bypasses are disabled. Downloads are bounded to four concurrent repositories, with a 2 GiB per-archive safety limit. Gzip trailer/CRC integrity is validated through EOF, and root/first-level LICENSE and NOTICE files are prioritized ahead of nested manifests. No package scripts, builds, containers or binaries are executed.

## License and source-use warning

The list intentionally includes candidates that may be source-available, copyleft or non-standard licensed (for example n8n, Piper, MinIO, k6, OpenBao and Syncthing). GitHub SPDX metadata and extracted license files are retained as evidence; they are not approval. Unknown license metadata is never guessed. Each candidate must be reviewed before use, and incompatible licenses must remain out of GLAFIRA core.

## Boundary

This is source acquisition only. No downloaded code is copied into GLAFIRA runtime directories or linked into Mother Core, Core Lite, Desktop, Android, Bridge, identity, permissions, databases or user data. Model weights, voice assets, binaries, secrets and user data are not acquired.
