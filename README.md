# GLAFIRA Open Source

**Status: owner-approved server-authoritative Mother Core architecture; product implementation remains incomplete.** Mother Core is the sole authority for shared data, identity, permissions and accepted operations. Android and GLAFIRA Server Desktop are authenticated clients. Windows Core Lite is a development/test harness only and is never an authority or production fallback. Architecture and implementation records remain subject to their stated evidence gates and separate owner authorization.

## Purpose
A modular, owner-controlled AI environment coordinating models, agents, tools, workflows, memory and devices. The server-hosted Mother Core (Python/FastAPI + PostgreSQL) is the sole shared authority. Android and Server Desktop authenticate to it through the Bridge/API. Client-local SQLite, where permitted, stores only cache, drafts and bounded outbox state. Core Lite is a non-authoritative development/test harness.

## Project boundary
GLAFIRA Open Source is independent of **GLAFIRA AI HUB**. It does not inherit that project's architecture, implementation, dependencies, repository history or technical debt by default. Ideas may be evaluated independently; code or architecture may be reused only after explicit technical, provenance, security and license review. Other ecosystem projects are out of scope unless separately approved.

## Principles
- Research existing solutions before writing custom code.
- Prefer mature, maintained and secure components with transparent provenance.
- Review each exact license and version; do not assume all candidates are permissively licensed.
- Isolate replaceable components behind documented interfaces where practical.
- Keep permitted client-local cache, drafts, outbox and bounded device-local inference resource-conscious. Offline client state never becomes an authoritative Mother Core or a silent authority failover.
- Minimize mandatory paid services and disclose recurring costs.
- Treat security, privacy, testing, accessibility and recovery as core requirements.
- Record evidence and rationale for every decision.

## Supply Chain & Verification

External source archives and downloaded build inputs must have an approved source, an exact version or revision pin, and a trusted SHA-256 digest recorded in the relevant lock/verification metadata. The digest is checked before an artifact is accepted, extracted, compiled, or otherwise used. A missing, mismatched, or unverifiable digest is a hard failure; checksum verification must not be bypassed to make acquisition succeed.

This policy applies to downloaded AndroidX source JARs, Windows native source archives/catalog inputs, and Tauri and Portfolio acquisition artifacts. Unverified external dependencies are prohibited. Direct HTTPS acquisition may be used where proxy infrastructure is unavailable; transport choice does not replace source pinning or SHA-256 verification.

- `.github/workflows/androidx-source-jars.yml` acquires the pinned AndroidX source JAR inputs and relies on the repository's Gradle verification metadata to validate artifact checksums before use.
- `.github/workflows/windows-native-source-catalog.yml` acquires pinned Windows native source inputs in direct-download mode and validates them against recorded SHA-256 values before accepting the catalog artifacts.
- Tauri and Portfolio downloads are subject to the same pinned-source and SHA-256 acceptance rule; they must not be consumed unless the corresponding expected digest is available and verified.

The workflows are automation for acquisition and verification, not an approval mechanism for arbitrary upstream content. Review source changes, pins, and digest updates as supply-chain changes.

See [SECURITY.md](SECURITY.md) for the security policy and vulnerability-reporting process.

## Documents
- [GLAFIRA Server Desktop — product and engineering specification](docs/architecture/GLAFIRA_MOTHER_DESKTOP.md)
- [Owner Architecture Blocks — Integration Register](docs/governance/OWNER_ARCHITECTURE_BLOCKS_INTEGRATION.md)
- [Cross-stage Reusable Block Integration Map — portfolio-wide reuse-first register](docs/governance/CROSS_STAGE_REUSABLE_BLOCK_INTEGRATION_MAP.md)
- [Automated PR Review and Merge Policy](docs/governance/AUTOMATED_PR_MERGE_POLICY.md)
- [Architecture Audit 02 — owner requirements integration](docs/architecture/ARCHITECTURE_AUDIT_02_OWNER_REQUIREMENTS_INTEGRATION.md)
- [Contracts v1 — OpenAPI, JSON Schema and compatibility fixtures](contracts/v1/README.md)
- [Agent Permission Matrix](docs/architecture/AGENT_PERMISSION_MATRIX.md)
- [Coding Worker / Tester Agent System](docs/architecture/CODING_WORKER_TESTER_SYSTEM.md)
- [Mandatory repository agent instructions](AGENTS.md)
- [Active machine-readable coding tasks](.autonomy/tasks/active/)
- [Independent Pull Request Policy](docs/governance/INDEPENDENT_PULL_REQUEST_POLICY.md)
- [Machine-readable Autonomy Control Plane](.autonomy/README.md)
- [Machine-readable module specifications](specs/README.md)
- [Project vision](PROJECT_VISION.md)
- [Master architecture proposal](MASTER_ARCHITECTURE.md)
- [Independent architecture audit and optimization plan](AUDIT_AND_OPTIMIZATION_PLAN.md)
- [Repository layout and package boundaries (proposal)](docs/architecture/REPOSITORY_LAYOUT.md)
- [Dependency management and native artifact policy](docs/architecture/DEPENDENCY_MANAGEMENT.md)
- [Framework and platform evaluation plan](docs/architecture/FRAMEWORK_EVALUATION_PLAN.md)
- [CI automation plan](docs/architecture/CI_AUTOMATION.md)
- [Owner decision queue (unresolved decisions only)](docs/architecture/OWNER_DECISION_QUEUE.md)
- [Canonical P0.1 architecture baseline and ADR precedence](docs/architecture/P0_1_CANONICAL_ADR_AND_TOPOLOGY.md)
- [Implementation register — verified code vs. specifications](docs/IMPLEMENTATION_REGISTER.md)
- [Project status and workstream register](STATUS.md)
- [Accepted owner decisions 1–54 (ADR-0006)](docs/architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md)
- [Core, Server, Bridge, Security and Release Decisions (ADR-0007)](docs/architecture/adr/0007-core-server-bridge-security-release-decisions.md)
- [Privacy, Backup, Remote Access and Contribution Governance (ADR-0008)](docs/architecture/adr/0008-privacy-backup-remote-access-and-contribution-governance.md)
- [Product Scope Freeze](docs/architecture/PRODUCT_SCOPE_FREEZE.md)
- [Experimental RRS archive — frozen until v1.0](docs/experimental/rrs/README.md)
- [Architecture Decision Records and template](docs/architecture/adr/README.md)
- [ADR-0015 — temporary components and architecture-label policy](docs/architecture/adr/0015-temporary-component-policy.md)
- [Local AI Runtime v0.1 — scope, architecture and estimate](docs/architecture/LOCAL_AI_RUNTIME_V0_1_PLAN.md)
- [Privacy-graded telemetry specification](docs/architecture/PRIVACY_TELEMETRY_SPEC.md)
- [Model weights and runtime license ledger](docs/architecture/MODEL_LICENSE_LEDGER.md)
- [Client ↔ Server synchronization semantics](docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md)
- [Architecture proposals — research update (2026-12-04)](ARCHITECTURE_PROPOSALS_RESEARCH_2026-12-04.md)
- [Visual design system & UI architecture proposal (research only)](docs/design/DESIGN_SYSTEM_PROPOSAL.md)
- [Design token scaffold](docs/design/tokens.json)
- [Software dependency ledger](docs/dependencies/dependency-ledger.csv)
- [Roadmap](MASTER_ROADMAP.md)
- [Subproject breakdown](SUBPROJECTS.md)
- [OSS candidate catalogue](OSS_COMPONENT_CATALOG.md)
- [Audit standard](AUDIT_STANDARD.md)
- [License policy](LICENSE_POLICY.md)
- [ASSETS_LEDGER — asset provenance and licensing](docs/design/ASSETS_LEDGER.md)
- [Component selection process](COMPONENT_SELECTION.md)

## Architecture labels
Stage 1 and Stage 2 are architecture/deployment labels, not project phases or a required delivery sequence. The server-hosted Mother Core (Python 3.12/FastAPI + PostgreSQL) is the sole authority for shared data, identity, permissions and operations. Android and GLAFIRA Server Desktop (Tauri 2 + React/TypeScript) are authenticated clients. The Bridge/API is transport only. Client-local SQLite is restricted to permitted cache, drafts and bounded outbox state. Windows Core Lite + SQLite may be used only as a development/test harness; it is not a product authority, production fallback or alternate writer. RRS remains frozen until v1.0 and explicit scope reopening.

**RRS is out of scope until v1.0. WS13–WS16 are frozen and archived under docs/experimental/rrs; they are not active roadmap or implementation work.** See [Product Scope Freeze](docs/architecture/PRODUCT_SCOPE_FREEZE.md) and [ADR-0006](docs/architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

Entries in the OSS catalogue remain research candidates and are not approved by listing. The v0.1 selections explicitly recorded in ADRs are accepted only within their stated scope and conditions. The repository is licensed under **Apache-2.0** (ADR-0007); see the root [LICENSE](LICENSE). The dependency compatibility and notices audit remains in progress; publication of the project license does not imply that third-party dependencies or assets have been cleared. No production-readiness or compatibility claim is made.

## Help design the architecture

**Everyone is invited to contribute.** The Stage 1 product topology and accepted v0.1 technology baseline are recorded in the controlling ADRs. Implementation is still incomplete, and several implementation details remain open; we want practical, evidence-based proposals rather than unverified endorsements of listed technologies.

Please help us:
- Find mature open-source projects that could replace a candidate currently listed here.
- Suggest additional components or approaches that solve a missing requirement.
- Compare alternatives and explain trade-offs, limitations and integration effort.
- Identify missing capabilities, risks, security/privacy concerns and ways to simplify or improve the design.
- Suggest combinations of existing projects that work better together than a custom implementation.

### Where to comment

Use the [Architecture discussion index](https://github.com/micronizationlab/glafira-open-source/issues/14) and choose the issue for the relevant workstream (00–16). Each issue is a focused public discussion thread. You can comment, ask questions, challenge assumptions and submit alternatives. If a proposal spans several areas, link the related discussions.

For each technical proposal, please include where possible:
1. Workstream/package number (for example, 03.02 or 06.04).
2. Project/repository link and the exact component/version reviewed.
3. What requirement it solves and whether it replaces or complements an existing candidate.
4. License and any restrictions relevant to the intended use.
5. Maintenance/release activity and known security concerns.
6. Supported platforms, offline/local operation and approximate resource requirements.
7. Advantages, disadvantages, integration complexity and alternatives.
8. Evidence: documentation, tests, benchmarks or real deployment experience.

**No catalogue candidate is pre-approved by listing.** Suggestions will be evaluated for fitness, security, license compatibility, maintainability, performance, platform support, autonomy and total cost. Please explain the reasoning behind recommendations; popularity alone is not enough.

Respectful, evidence-based criticism is welcome. The goal is to design the strongest practical architecture using proven open-source solutions wherever they fit.


## Hybrid Phone + Server architecture

The [Phone + Windows Core Lite Architecture](docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md) is a historical/test-harness reference only where it describes Core Lite as an authority. Its authority claims are superseded. The controlling architecture is the server-hosted Mother Core with Android and Server Desktop as authenticated clients; Core Lite is dev/test-only. See ADR-0010, ADR-0011 and the current topology clarification in the ADR index.

- [Architecture Audit 01 — platform boundaries and MVP reconciliation](docs/architecture/ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md)
