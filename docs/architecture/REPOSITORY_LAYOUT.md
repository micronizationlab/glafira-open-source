# Repository Layout Proposal

**Status: proposed repository organization; pending owner review and independent audit.**
**Scope:** directory boundaries and package responsibilities only. This document does not approve frameworks, dependencies, licenses, deployment topology, or visual tokens.

## Goals

- Keep documentation, reusable packages, applications, tests, and build tooling distinct.
- Define contracts before implementation-specific adapters.
- Allow platform-specific implementations without leaking platform details into shared domain logic.
- Keep candidates replaceable and record material choices in Architecture Decision Records (ADRs).
- Avoid creating empty package shells or placeholder implementations before a package has an owner, contract, tests, and acceptance criteria.

## Proposed tree

```text
glafira-open-source/
├── docs/
│   ├── design/
│   │   ├── tokens.json                 # Owner-approved light-theme starter tokens
│   │   ├── asset-ledger.csv            # Asset provenance and license ledger
│   │   ├── BRAND.md
│   │   ├── DESIGN_PRINCIPLES.md
│   │   ├── components/
│   │   ├── accessibility/
│   │   └── qa/
│   └── architecture/
│       ├── REPOSITORY_LAYOUT.md
│       └── adr/
│           ├── README.md
│           └── 0000-template.md
├── packages/
│   ├── core-shared/
│   ├── ui-compose/                     # Conditional on UI/accessibility decision
│   ├── voice/
│   │   ├── speech-to-text/
│   │   └── text-to-speech/
│   ├── sync/
│   │   ├── sync-contract/
│   │   ├── syncthing-adapter/          # Candidate only
│   │   ├── backup-contract/
│   │   └── restic-adapter/             # Candidate only; likely process/CLI boundary, not assumed API
│   └── mcp/
│       └── mcp-client-adapter/
├── apps/
│   ├── android/                        # Required Stage 1 mobile client
│   ├── server-desktop/                 # Required Stage 1 Windows client (Tauri 2)
│   ├── ios/                            # Later platform; outside Stage 1
│   └── windows-agent/                  # Later platform; outside Stage 1
├── server/
│   ├── mother-core/                    # Python 3.12 / FastAPI authority
│   ├── persistence/                    # PostgreSQL schema/migrations
│   ├── model-runtime/                  # Approved server inference adapters
│   └── workers/                        # Isolated bot/agent execution
├── build-logic/
├── tests/
│   ├── integration/
│   ├── system/
│   ├── compatibility/
│   └── accessibility/
└── scripts/
    ├── generate_tokens.sh
    └── check_licenses.py
```

The tree is a target proposal, not an instruction to create every directory immediately. Package names may be adjusted after interfaces and deployment boundaries are validated.

## Package boundaries

### `packages/core-shared/`

Owns platform-neutral domain types, use cases, typed contracts, and state/event definitions that genuinely can be shared. It must not contain UI widgets, platform permission prompts, secret material, or authoritative security decisions delegated to presentation state. The authoritative Core enforces authorization at execution time.

### `packages/ui-compose/`

A conditional shared UI package. Compose Multiplatform and Material 3 remain candidates, not decisions. Keep it separable from domain logic. Select it only if the agreed iOS VoiceOver, Dynamic Type, semantic navigation, focus, performance, and packaging gates pass. Otherwise evaluate native SwiftUI for iOS while retaining shared KMP domain logic where justified.

### Voice packages

Speech recognition and speech synthesis are separate capabilities and separately replaceable packages:
- `speech-to-text/`: recognition engine adapter (whisper.cpp is one candidate).
- `text-to-speech/`: synthesis engine adapter (Piper is one candidate).

Keep FFI/native bindings, model acquisition, runtime packaging, and model/voice asset licenses isolated and documented. Engine and model licenses are separate review items.

### Sync and backup packages

Do not treat synchronization and backup as the same operation:
- `sync-contract/`: device/data synchronization semantics, conflict handling, lifecycle, and consistency guarantees.
- `syncthing-adapter/`: optional adapter if Syncthing is selected and platform support is demonstrated.
- `backup-contract/`: backup, retention, integrity, encryption, restore, and restore-verification semantics.
- `restic-adapter/`: optional integration boundary. Do not assume Restic exposes an embeddable library/API suitable for every target; evaluate process/CLI invocation, packaging, platform support, and operational constraints.

The contracts must not depend on a particular vendor. iOS background execution limitations must be explicitly represented; do not promise continuous background sync.

### MCP package

The MCP client adapter implements protocol interoperability only. MCP is not an authorization or isolation boundary. The Core must independently validate identity, permissions, exact action arguments, target resources, approval scope, and execution sandboxing.

### Applications

- `android/`: Android app and APK/AAB packaging.
- `ios/`: iOS app; implementation may be shared UI or native SwiftUI depending on evidence and owner decision.
- `server-desktop/`: required Stage 1 Windows client using the accepted Tauri 2 + Rust shell and React/TypeScript/Vite frontend. It combines ordinary desktop capabilities with approved server-administration modules but does not host or supervise Mother Core.
- `ios/` and `windows-agent/`: later platforms outside Stage 1; do not treat them as current release requirements.

## Build, tests, and scripts

- `build-logic/`: shared build conventions, version catalogs, compiler/toolchain policy, and reproducible build configuration. Avoid duplicating build logic across apps and packages.
- `tests/`: cross-package integration, system/end-to-end, compatibility, and accessibility evidence. Unit tests remain close to the package they validate where practical.
- `scripts/generate_tokens.sh`: invoke Style Dictionary only after the token schema and pipeline are approved; generated outputs must be reproducible and must not be edited manually.
- `scripts/check_licenses.py`: inspect direct and transitive software dependencies, bundled assets, fonts, icons, native binaries, and model/voice artifacts. A script is an aid, not a substitute for human license review.

## Design source of truth

`docs/design/tokens.json` is the owner-approved authored source for the current semantic light-theme starter values. `docs/design/tokens.schema.json` defines its structural contract. CI validates the schema, requires the complete eleven-pair light-theme contrast set, binds each contrast fixture to its source palette token, and calculates each declared ratio. This starter does not constitute a complete production design system: dark-theme values, component mappings, platform outputs, token generation, and native accessibility evidence remain follow-up work. Style Dictionary remains a candidate only; no generator or generated Kotlin/Swift/CSS outputs are selected or enabled.

`docs/design/asset-ledger.csv` records at minimum: asset identifier, asset type, source URL, exact version/revision, author, license identifier, license text/source, attribution, modifications, permitted use, target platforms, review status, reviewer, and review date. Include fonts, icons, illustrations, logos/marks, native binaries, and model/voice assets where applicable.

## ADR governance

Every material technology or boundary decision gets an ADR under `docs/architecture/adr/`. An ADR records:
- status (proposed, accepted, rejected, superseded);
- context and requirements;
- decision owner and date;
- alternatives considered, including doing nothing;
- evidence and validation method;
- exact upstream project, version, and direct/transitive license findings;
- security, privacy, accessibility, platform, resource, maintenance, and cost consequences;
- migration/exit strategy and triggers for reconsideration;
- links to implementation, tests, and relevant issues/PRs.

An ADR is not accepted merely because a dependency appears in a catalog, proposal, build file, or directory name. Owner approval is explicit.

## Implementation gate

Create a package only when its boundary, accountable owner, public contract, dependency direction, acceptance criteria, test strategy, and audit status are documented. Do not create empty shells or introduce dependencies solely to make the tree look complete.

## Non-decisions

This proposal does not select KMP/CMP, Material 3, Tauri, whisper.cpp, Piper, Syncthing, Restic, MCP SDKs, Style Dictionary, any license, or production token generation; the separately owner-approved light-theme starter values are recorded in `docs/design/tokens.json`. All remain subject to independent review and explicit owner decisions.


## Dependency and automation foundation

The repository now includes a separate software dependency ledger at `docs/dependencies/dependency-ledger.csv`; the design asset ledger remains separate. The owner-approved light-theme starter token source and its JSON Schema live at `docs/design/tokens.json` and `docs/design/tokens.schema.json`. The token file records approved starter palette and semantic values; it does not select a UI framework, complete a dark theme, or claim production UI accessibility.

The active PR Gate validates the design token JSON Schema, complete palette-bound contrast fixtures, and calculated WCAG contrast ratios; it also runs architecture-contract and license/provenance checks. These checks do not claim that a product UI is accessible or that all transitive licenses have been legally cleared. CycloneDX SBOM generation and platform build workflows must be added when actual build manifests and selected toolchains exist.

See:
- [Dependency management and native artifact policy](DEPENDENCY_MANAGEMENT.md)
- [Framework and platform evaluation plan](FRAMEWORK_EVALUATION_PLAN.md)
- [CI automation plan](CI_AUTOMATION.md)
- [Owner decision queue](OWNER_DECISION_QUEUE.md)


## WS13–WS15 service boundaries

The detailed service proposals live in:
- [WS13 External Kadrovik — OSINT Product](../products/KADROVIK_EXTERNAL_OSINT.md)
- [WS14 Internal Kadrovik — Network Workforce Orchestrator](NETWORK_WORKFORCE_ORCHESTRATOR.md)
- [WS15 Token Economy and Settlement](../economy/TOKEN_ECONOMY.md)

These are logical boundaries, not permission to create empty directories. Create packages only after contracts, owners, threat models, acceptance tests and deployment profiles are agreed.

- External Kadrovik owns lawful OSINT request handling, source connectors, identity matching, evidence provenance and customer reports. It calls WS15 through a narrow billing/settlement contract.
- Internal Kadrovik owns opt-in node enrollment, capabilities, scheduling, task execution protocol, verification, reputation and appeals. It publishes verified reward events to WS15.
- Token Ledger owns balances and postings. It accepts authenticated idempotent events from approved services; no other service may directly mutate balances or issue tokens.
- Keep customer OSINT data, worker/node telemetry and token accounting data in separate stores and access domains. Share only minimum settlement references.
- Do not route person-search, account-enumeration or sensitive OSINT tasks to general user devices by default.
- Do not implement Trust Score as an opaque single-number ban mechanism; retain evidence, reason codes, confidence, versioning and appeal.

### WS14–WS15 data model

The provisional relational data model, PostgreSQL DDL sketch, event-history requirements and ledger invariants for frozen WS14–WS15 are documented in [WS14–WS15 Data Model and PostgreSQL Schema Proposal](WORKFORCE_DATABASE_SCHEMA.md). This is architecture documentation only: do not create WS14–WS15 workforce/ledger packages, migrations or runtime dependencies before their v1.0 scope gate and owner approvals. This restriction does not defer the already accepted Stage 1 Mother Core PostgreSQL authority and persistence baseline in ADR-0001.


### WS16 B2B Campaign Platform

The customer-facing B2B campaign, tenant, API, dashboard, reporting and webhook proposal is documented in [WS16 Kadrovik B2B Campaign Platform](../products/KADROVIK_B2B_CAMPAIGNS.md). It is a logical service boundary only; do not create package shells until owner, contract, threat model, deployment profile and acceptance gates are approved. WS16 orchestrates WS14 and uses WS15 for all financial reservations and settlement.


### Hybrid Phone + Server architecture

- `docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md` defines the logical phone/server responsibility split, typed intent and task contracts, offline/reconciliation semantics, trust boundaries, per-workstream alternatives and acceptance tests.
- This is a design document only. It does not create runtime packages or mandate a server deployment, model provider, database or paid infrastructure.


## Canonical product application boundaries

The target layout must represent the five product groups explicitly. The following is a boundary correction to the illustrative tree above; it does not authorize empty package shells or select a framework:

```text
apps/
  android/                 # GLAFIRA Mobile / Android
  ios/                     # GLAFIRA Mobile / iOS
  desktop-windows/          # GLAFIRA Desktop, end-user app
  mother-console-windows/   # separate privileged admin app
  mother-server/            # GLAFIRA Mother modular-monolith server
  agent/
    protocol/               # platform-neutral manifest/task protocol
    windows/                # Windows node runtime, if approved
    linux/                  # Linux/server node runtime, if approved
packages/
  contracts/                # versioned schemas and generated bindings
  core-shared/              # platform-neutral domain/use cases
  policy-contract/          # policy interface; authoritative enforcement remains server/node-side
```

The exact directory names and languages remain subject to ADRs. Do not retain a single `desktop-tauri/` placeholder as a combined Desktop/Console product, and do not imply that `windows-agent/` provides a Linux server Agent. The five-product source of truth is [Product Topology](PRODUCT_TOPOLOGY.md); inter-product schemas and ownership are in [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md).


## Local AI Runtime v0.1 boundaries

The initial Android slice uses the existing WS02, WS03, WS06, WS09, WS11 and WS12 boundaries. Model Runtime Abstraction and Local Resource Governor are contracts inside WS02; KeyVault is inside WS06; Android lifecycle adapters live in WS09; telemetry evidence is owned by WS11. Do not create empty packages or separate services until implementation and an ADR justify them. See LOCAL_AI_RUNTIME_V0_1_PLAN.md.


## Stage 1 application and runtime profile (owner-approved, 2026-12-05)

The proposed directory tree above describes package boundaries; it must be interpreted using the canonical P0.1 topology and ADR-0005/0007.

- `apps/android/`: GLAFIRA Android, a Kotlin client. It contains presentation, Android platform adapters, permitted device-local state/cache/drafts and contract-bounded pending submissions. It does not contain an authoritative Mother Core or server task scheduler.
- `apps/server-desktop/` (or the exact path selected by the implementation layout): GLAFIRA Server Desktop, a Tauri 2 + Rust client with React/TypeScript/Vite frontend and approved server-administration modules. It does not host or supervise Mother Core.
- Server runtime packages: Python 3.12/FastAPI Mother Core, PostgreSQL authoritative persistence, Redis transient coordination, approved model runtime, bot containers and isolated workspaces. Exact package paths and deployment manifests must be confirmed before creating directories; this document does not claim they already exist.
- Bridge/API packages define authenticated client/server transport and synchronization. Bridge is not an authority.

Stage 1 has two user-facing applications: Android and Server Desktop. The server is runtime infrastructure, not a third user-facing application. Ordinary GLAFIRA Desktop is a later profile/build of the shared modular desktop codebase with server-administration modules excluded. No local authoritative Mother Core sidecar or two-local-Core topology is part of Stage 1.

The earlier 2026-12-04 two-local-Core integration-test description is retained only as historical decision context and is superseded for Stage 1. This is an architecture/documentation decision, not evidence that any client, server runtime, Bridge or synchronization protocol has been implemented.
