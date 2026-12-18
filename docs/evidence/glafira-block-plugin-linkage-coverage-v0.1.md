# GLAFIRA — cross-ecosystem block, library and linkage coverage map v0.1

**Snapshot:** 2026-12-18
**Issue:** #1122
**Purpose:** reconcile existing source catalogs and show what has actually been acquired, audited, integrated or approved.
**Completeness:** PARTIAL — this is a coverage map and gap register, not a claim that every available library or plugin has been found.

## 1. Inventory summary (do not add overlapping catalog counts)

| Ecosystem / area | Current catalog or implementation | Evidence | What the status means |
|---|---|---|---|
| Official Tauri v2 plugins | 30 official plugin crates and 27 published NPM wrappers | Source cache artifact #17146911666; SHA-256 `a09b48864f1c3d7044091636e8246b5d404080295e18f1a2ebfc3c3e671b2b61` | Source acquired in a separate catalog; not selected or linked into GLAFIRA runtime. Direct/transitive license metadata was recorded for this cache. |
| Tauri community plugins | 51 official-list entries, 48 unique repositories, five monorepo subpaths verified | PR #1112; run #50182460701; artifact #17176520399; SHA-256 `824dad975307e7c261ad2f91ed597f42eb804a4e3cfb47b9549bd556069781ae` | Source acquired only. Nine repositories have no license file and remain UNKNOWN. No plugin code or install scripts were executed. |
| Cross-stage reusable blocks | 54 public repositories, including Android/Kotlin | PR #1121; run artifact #17176185511; SHA-256 `aa1cc4944446c164d553ae8537413aba01b3194bd30f4f8105b637d9a3c46058` | 54/54 source snapshots acquired; catalog spans agents, automation, MCP, memory/search, policy, secrets, backup, sync, voice, observability, UI, workflow, messaging, object storage, crypto and Android libraries. |
| Rust/Wasm ecosystem | Seven candidates: Wasmtime, wasm-tools, wit-bindgen, Extism, Wasmer, wasmCloud and Tokio | PR #1119; run #50183777308; source artifact #17175988468; inventory artifact #17176692561 | Source acquired and inventory emitted. No candidate is selected for GLAFIRA runtime integration by this catalog. |
| Python MCP host | Separate MCP host v1 is merged | PR #1056 | A real isolated plugin host exists as a separately deployable runtime. It is not connected to Mother Core, Desktop, Android or Bridge. Its process boundary is not a kernel-enforced sandbox; do not run hostile third-party code or sensitive data through it until OS-level sandboxing is implemented and verified. |
| Rust/Wasm host | Standalone host candidate and source catalog | PR #1059 lineage; PR #1119 catalog | Keep separate from Tauri compile-time plugins. No Mother Core authority connection, no WASI imports or ambient filesystem/network/process access in the documented host candidate. OS-level sandbox and adversarial evidence remain gaps. |
| Android/Kotlin library candidates | JetBrains Koog, Vico, Coil, OkHttp, Guava, Protobuf, Kotlin coroutines and AndroidX among the 54-source portfolio | PR #1121 | Source snapshots only; not an Android plugin inventory, dependency approval or integration. Android-specific plugin discovery remains incomplete. |

Catalog counts overlap. In particular, the seven Rust/Wasm candidates may also be represented in broader cross-stage discovery; do not sum the row counts into a unique-repository total.

## 2. Linkage models — keep these categories distinct

1. **Tauri native plugin:** compile-time linked into the Desktop application at build time. It is not a dynamically downloaded runtime extension. Rust crate, JavaScript wrapper, capability declaration, permissions and OS APIs must be reviewed together.
2. **Tauri frontend wrapper:** JavaScript/TypeScript API that calls a Rust plugin. A wrapper alone does not establish that the native plugin is built, authorized or safe to expose.
3. **Python MCP host:** separately deployable process/runtime. MCP is a protocol, not an authority boundary or sandbox. The current host does not connect to Mother Core.
4. **Rust/Wasm host:** separately deployable candidate for signed Wasm packages. It is not the same mechanism as Tauri plugins. OS sandboxing and adversarial isolation remain separate gates.
5. **Android/Kotlin library:** linked through Gradle into the Android app. It is not automatically a GLAFIRA plugin; dependency lock, verification metadata, license, permissions, platform support and data access all require review.
6. **Server/infrastructure block:** an independently deployed service or library (e.g. vector store, messaging, backup, secrets or workflow engine). Source acquisition does not authorize a service, database, network dependency or production topology.
7. **UI/component library:** build-time frontend dependency, not an agent, plugin host or authority component.

## 3. Current integration state

| Component | State | Boundary |
|---|---|---|
| Tauri Store / Window State / Updater | **Linked and registered on current main**: Store `2.5.1`, Window State `2.5.1`, Updater `2.14.1`; exact pins in Desktop Cargo manifest/lock and native Builder registration in `main.rs` | Store is limited to the allowlisted active-page preference; Window State persists position/size/maximized only; Updater requires signed versions in `tauri.conf.json`. Runtime linkage is verified; complete direct/transitive LICENSE/NOTICE evidence for all three plugins remains pending in the release SBOM. This is not proof of release-key provisioning or complete Core Lite updater rollout. |
| Python MCP host v1 | MERGED (#1056) | Separate process; no Mother Core authority connection. OS sandbox gap remains. |
| Tauri official/community source caches | Acquisition PRs #1112 and official catalog evidence | Source only; no package installed or capability granted. |
| Rust/Wasm source candidates | PR #1119 | Source only; no candidate selected. |
| 54-source portfolio catalog | PR #1121 | Source only; no runtime linkage. |
| Android/Kotlin candidate libraries | PR #1121 catalog | Not an approved dependency set; no new Android dependency is authorized by this map. |

## 4. Discovery and evidence gaps

These are explicit gaps; the current inventories do not prove they are exhaustive.

### P0 — before any package is adopted
- Complete per-package SPDX/license and NOTICE review. The nine community repositories without a license file remain UNKNOWN; do not infer permissive licensing.
- Build a direct and transitive dependency graph for each candidate, including native binaries, build scripts, code generation, system libraries and platform-specific dependencies.
- Record publisher identity, repository ownership, release provenance, signed tags/artifacts where available, maintenance cadence and security advisory history.
- Map Tauri permissions/capabilities and Android permissions to the exact feature and data path. No broad capability grants.
- Distinguish source acquisition, license audit, security review, build verification, integration test, runtime adoption and production approval as separate states.

### P1 — additional ecosystem discovery
- Android-specific plugin and native SDK ecosystems beyond the general Kotlin library shortlist.
- Rust native crates and OS integration libraries beyond the seven Wasm candidates.
- Python MCP server/tool catalogs and their publisher/trust models.
- Node.js/TypeScript extension ecosystems beyond the Tauri list, including automation and workflow extension packages.
- Windows desktop integration APIs and Tauri plugin packages not listed on the pinned official/community index.
- Browser automation/extension interfaces, local IPC, device discovery, sync, backup and notification adapters.
- Model/runtime adapters and local inference tooling, separated from agent frameworks and RAG/vector-store products.
- License and dependency overlap across the 54-source portfolio, official Tauri workspace and community plugin list.

### P2 — architecture-specific evaluation (not selected here)
- Compare static linking, separate-process MCP, Wasm components and remote service adapters only after their trust, update, permission and rollback models are evidenced.
- Evaluate resource budgets, offline behavior, Windows/Android support, portability and data-boundary fit.
- No production database, authority, fencing, sandbox architecture or dynamic package mechanism is chosen by this document.

## 5. Rules for future acquisition and integration

- Acquire source before selecting; pin upstream commit/tag and archive digest.
- Do not execute source, build scripts, containers or binaries during source acquisition.
- One PR = one independent task. Do not combine ecosystem acquisitions or stack dependent PRs.
- A plugin is not “integrated” until the exact dependency is in the correct manifest and lockfile, licenses and notices are complete, capabilities are least-privilege, tests run on the exact PR head, and rollback is documented.
- No candidate gets Mother Core authority, Owner data, sessions, secrets, Bridge access or cross-device permissions by default.
- Keep commercial/private implementation details out of the public repository.

## 6. Conclusion

The project has broad source coverage across Tauri, Python MCP, Rust/Wasm and Android/Kotlin, but **the discovery is not complete**. Current numbers are bounded catalogs, not an exhaustive census of every block, linkage or library. The next work should close the evidence gaps above, beginning with license/provenance and transitive dependency graphs, while keeping all runtime integration decisions separate.
