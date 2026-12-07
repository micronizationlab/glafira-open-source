# GLAFIRA Open Source

**Status: owner-approved Stage 1 / v0.1 architecture baseline; product implementation remains incomplete.** The repository contains accepted server Core, Android and Server Desktop decisions (see ADR-0001 through ADR-0009 and the P0.1 canonical baseline), architecture specifications, validation tooling and an Android demonstration shell. It does not yet contain a working server-hosted GLAFIRA Mother Core or a production user journey. Other candidates remain unapproved until separately accepted.

## Purpose
A modular, owner-controlled AI environment coordinating models, agents, tools, workflows, memory and devices. Long-term platform scope may extend across Android, Windows, iOS and owner-operated hosting; Stage 1 is limited to GLAFIRA Android and GLAFIRA Server Desktop as authenticated clients of the server-hosted Mother Core.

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

## Documents
- [GLAFIRA Server Desktop — product and engineering specification](docs/architecture/GLAFIRA_MOTHER_DESKTOP.md)
- [Owner Architecture Blocks — Integration Register](docs/governance/OWNER_ARCHITECTURE_BLOCKS_INTEGRATION.md)
- [Automated PR Review and Merge Policy](docs/governance/AUTOMATED_PR_MERGE_POLICY.md)
- [Architecture Audit 02 — owner requirements integration](docs/architecture/ARCHITECTURE_AUDIT_02_OWNER_REQUIREMENTS_INTEGRATION.md)
- [Contracts v1 — OpenAPI, JSON Schema and compatibility fixtures](contracts/v1/README.md)
- [Agent Permission Matrix](docs/architecture/AGENT_PERMISSION_MATRIX.md)
- [Coding Worker / Tester Agent System](docs/architecture/CODING_WORKER_TESTER_SYSTEM.md)
- [Mandatory repository agent instructions](AGENTS.md)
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
- [Stage 1 Component Ledger](docs/specs/component-ledger-stage1.md)
- [Stage 1 Quick Wins and acceptance criteria](docs/specs/stage1-quick-wins.md)
- [Proposed Stage 1 authority correction (ADR-0017)](docs/architecture/adr/0017-stage1-authority-model-correction.md)
- [Proposed offline sync refinement (ADR-0018)](docs/architecture/adr/0018-stage1-offline-sync-protocol-refinement.md)
- [Proposed Model Router policy (ADR-0019)](docs/architecture/adr/0019-stage1-model-router-policy.md)
- [OSS candidate catalogue](OSS_COMPONENT_CATALOG.md)
- [Audit standard](AUDIT_STANDARD.md)
- [License policy](LICENSE_POLICY.md)
- [ASSETS_LEDGER — asset provenance and licensing](docs/design/ASSETS_LEDGER.md)
- [Component selection process](COMPONENT_SELECTION.md)

## Current phase
Stage 1: GLAFIRA Android + GLAFIRA Server Desktop as authenticated clients of the server-hosted, server-authoritative Mother Core; Bridge/API is its authenticated transport boundary, not an authority of its own. Delivery proceeds through Android first and Server Desktop next → later ordinary GLAFIRA Desktop build profile and platform expansion → RRS only after Stage 1 acceptance and explicit v1.0 scope reopening.

**RRS is out of scope until v1.0. WS13–WS16 are frozen and archived under docs/experimental/rrs; they are not active roadmap or implementation work.** See [Product Scope Freeze](docs/architecture/PRODUCT_SCOPE_FREEZE.md) and [ADR-0006](docs/architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

Entries in the OSS catalogue remain research candidates and are not approved by listing. The v0.1 selections explicitly recorded in ADRs are accepted only within their stated scope and conditions. The project-level license direction is **Apache-2.0**, recorded in ADR-0007. Before publishing the LICENSE file or distributing releases, complete the dependency compatibility and notices audit. No production-readiness or compatibility claim is made.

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

The [Phone + Server Hybrid Architecture](docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md) is the current Stage 1 architecture specification for Android and Server Desktop as authenticated clients of server-hosted Mother. Its earlier phone-first/local-authority proposal is retained as a clearly marked historical section and is superseded for Stage 1. Only compatible privacy, resource and client-cache ideas may be reused after explicit mapping.

- [Architecture Audit 01 — platform boundaries and MVP reconciliation](docs/architecture/ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md)
