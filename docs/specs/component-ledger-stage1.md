# Stage 1 Component Ledger

**Status:** proposed consolidated ledger; it does not silently approve catalogue candidates or claim product completion.

**Scope:** GLAFIRA Android and GLAFIRA Server Desktop only. RRS and Stage 2 infrastructure are excluded. A component is approved only for the exact role and conditions stated below. Approval of an interface does not approve every implementation or transitive dependency.

## Approved Stage 1 baseline

| Component | Status | Stage | Decision |
|---|---|---|---|
| Python 3.12 + FastAPI | approved baseline | Stage 1 Core | Keep business/application logic in the Python Core. Use typed, authenticated API boundaries. No parallel business logic in Rust/React. |
| SQLite | approved baseline, scoped | Stage 1 local profile | Core-owned durable store for the bounded Core Lite profile and deterministic development/test use. It is not a distributed server database or an authority by virtue of being local. |
| Tauri 2 + React/TypeScript | approved baseline | Stage 1 Server Desktop | UI shell, navigation, narrow OS integration and Core process lifecycle only. No authoritative business rules. |
| Kotlin + Android platform APIs | approved baseline | Stage 1 Android | Native client and device integrations. Android client state is not shared/server authority. |
| Jetpack Compose | approved target UI | Stage 1 Android | Approved UI toolkit direction; current implementation status must be checked against the implementation register (the current shell may still use Views). |
| Room | approved target persistence | Stage 1 Android | Device-local persistence/outbox adapter only. Must not become shared authority. Confirm current usage before claiming implementation. |
| DataStore | approved target settings | Stage 1 Android | Device-local preferences/configuration only; never store bearer tokens or private keys as ordinary preferences. |
| Android Keystore | approved security baseline | Stage 1 Android | Protect non-exportable device key material and sensitive credentials; validate actual key-use and backup exclusions. |
| SQLAlchemy + Alembic | approved only where already pinned in Core manifests | Stage 1 Core | Use for persistence/migrations only if present in the current locked dependency set. Verify actual use and avoid duplicating the existing SQLite migration mechanism. |
| age (FiloSottile/age) | approved limited-purpose tool; integration gate remains | Stage 1 export | Use for explicitly initiated, locally encrypted export archives. Upstream license is BSD-3-Clause, not Apache-2.0. Prefer the stable release line (v1.4.0 observed 2026-12-01); verify signatures/checksums, Windows packaging and recovery-key UX before bundling. No automatic cloud upload. |
| sqlite-vec | approved for Desktop proof-of-concept only | Stage 1 Desktop derived index | Optional derived vector index, never canonical memory/data. Stable line observed at v0.1.9; v0.1.10-alpha.4 is prerelease and must not be pinned for production. Verify SQLite ABI, Windows x64 packaging, extension loading policy, rebuild/reindex and deletion behavior. Android/NDK is not approved. |
| Kermit | approved Android logging library, with application-owned redaction | Stage 1 Android | Structured logging facade (upstream 2.2.0 observed; Apache-2.0). Kermit does not itself guarantee PII/secret redaction. Add a typed safe-event wrapper and redact before calling Kermit. Verify exact Kotlin/AGP compatibility and release pin. |

## Not approved — research candidates only

| Component | Status | Stage | Decision |
|---|---|---|---|
| SyncForge | candidate-stage1 | Stage 1 Android | Evaluate as an Android outbox/sync implementation behind the existing protocol. Do not replace the protocol or add it before API stability, Room migrations, retry semantics, security and backend adapter tests pass. |
| Syncular | candidate-stage1 | Stage 1 research only | Evaluate its commit-log protocol and Rust/Kotlin/Tauri client bindings. It is pre-1.0 and its documented server adapters are Bun/Node/Cloudflare Workers, not Python/FastAPI; a Python adapter would be custom work. No adoption now. |
| offline-sync-sdk | candidate-stage1 | Stage 1 Core research | Evaluate as a possible Python outbox/gateway adapter. Public package documentation describes a beta API, Python >=3.12 and MIT license; host application still owns auth/authorization. Validate SQLite transaction guarantees and compatibility with the canonical operation envelope before use. |
| local-engine-router | candidate-stage1 | Stage 1 local-model research | Evaluate only behind ModelRouter/ProviderAdapter. Upstream package/repo observed as MIT; verify exact API, engine lifecycle, process isolation, local-only routing, secret handling and no-cloud-fallback behavior. Not a replacement for Core's policy boundary. |
| radlab-llm-router | candidate-stage1 (deferred; Stage 2 fit) | Stage 2 evaluation only | Apache-2.0 upstream observed; supports multiple provider families and optional features. It is not to be installed or enabled in Stage 1. Re-evaluate only after Stage 2 scope is opened; inspect optional Redis, masking plugins, authentication defaults and transitive dependencies. |
| Synora | candidate-stage1 (reference only; source needs verification) | Stage 1 security research | No unique upstream repository/version was verified from the supplied name. Treat only as a pairing/E2EE design reference after the exact source is identified. Do not add as a dependency or copy cryptographic design without review. |

## Decision rules

1. A row marked approved is approved only for the stated bounded purpose, not for unrelated features.
2. No candidate becomes approved by appearing in this ledger or the OSS catalogue.
3. Before dependency pinning, record exact upstream URL, immutable version/tag/commit, SPDX license, direct/transitive dependency licenses, platform support, security advisories and maintenance evidence.
4. Do not add a dependency if a small existing interface/adapter suffices.
5. Keep Core business logic in Python/FastAPI. Tauri/React is a shell; Android is an authenticated client.
6. No Stage 2 infrastructure is to be installed as part of this ledger.
7. Any encrypted export must keep passphrases/private identities out of command-line arguments, logs, model context and ordinary configuration. Test restore, key loss and corrupted archive handling.
8. A vector index is derived/rebuildable. Source records and their authorization/retention rules remain authoritative elsewhere.
9. Logs are metadata-first. Redaction occurs before formatting/output; tests must inject sentinel secrets and prove they never appear in logs.

## Evidence snapshot

Repository and upstream checks performed for this proposal on 2026-12-07:
- age: GitHub release v1.4.0; BSD-3-Clause.
- sqlite-vec: latest release visible was v0.1.10-alpha.4 (prerelease); stable v0.1.9; Apache-2.0.
- Kermit: release 2.2.0; Apache-2.0; Kotlin Multiplatform logging.
- SyncForge: Arsenoal/syncforge; Apache-2.0 metadata; no GitHub release objects observed. Documentation mentions Maven artifacts but public API maturity requires independent verification.
- Syncular: syncular/syncular; Apache-2.0; pre-1.0 (0.112.0 release observed); Bun/Node/Workers server adapters.
- local-engine-router: rxxusp/local-engine-router; MIT; v0.7.1 observed.
- radlab-dev-group/llm-router: Apache-2.0; v1.1.12 observed.
- offline-sync-sdk: PyPI documentation says beta, Python >=3.12 and MIT; exact upstream repository/release provenance must be pinned before adoption.
- Synora: upstream identity/version not verified.

This evidence is a research snapshot, not a security audit, legal opinion or dependency lock decision.
