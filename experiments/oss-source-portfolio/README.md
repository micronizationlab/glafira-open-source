# GLAFIRA OSS source portfolio

This is a source-acquisition queue, not an approved dependency list.

- `catalog.json` enumerates currently identified OSS upstream repositories across the project areas already represented in `OSS_COMPONENT_CATALOG.md`, plus the official Tauri plugin workspace and six Windows-native repositories.
- The workflow downloads exact default-branch commit snapshots as compressed source archives and publishes them with a SHA-256/provenance inventory.
- No source is built, installed, executed, copied into an application, or added to a runtime manifest.
- Each source must receive an exact-version license/NOTICE, maintenance, security, platform, transitive-dependency and architecture review before integration.
- Archives are retained as a GitHub Actions artifact for 90 days; they are not committed into `main` because many upstream repositories are large and redistribution terms vary.
- Per-archive cap: 512 MiB; aggregate cap: 8 GiB. Oversized, unavailable or aggregate-cap-exceeding repositories are explicitly reported rather than silently omitted.
- The catalog is a snapshot of currently known sources, not a claim that every OSS project worldwide has been discovered. The planned post-acquisition search will expand it.

Run: Actions → OSS source portfolio acquisition → Run workflow.
