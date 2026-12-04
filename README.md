# GLAFIRA Open Source

**Status: owner-approved v0.1 architecture baseline; product implementation remains incomplete.** The repository contains accepted Core/Android decisions (see ADR-0001 and ADR-0002), architecture specifications, validation tooling and an Android demonstration shell. It does not yet contain a working GLAFIRA Core or a production user journey. Other candidates remain unapproved until separately accepted.

## Purpose
A modular, owner-controlled AI environment coordinating models, agents, tools, workflows, memory and devices across Android, Windows, iOS and self-hosted environments.

## Project boundary
GLAFIRA Open Source is independent of **GLAFIRA AI HUB**. It does not inherit that project's architecture, implementation, dependencies, repository history or technical debt by default. Ideas may be evaluated independently; code or architecture may be reused only after explicit technical, provenance, security and license review. Other ecosystem projects are out of scope unless separately approved.

## Principles
- Research existing solutions before writing custom code.
- Prefer mature, maintained and secure components with transparent provenance.
- Review each exact license and version; do not assume all candidates are permissively licensed.
- Isolate replaceable components behind documented interfaces where practical.
- Prioritize local-first, offline-capable and resource-conscious operation where feasible.
- Minimize mandatory paid services and disclose recurring costs.
- Treat security, privacy, testing, accessibility and recovery as core requirements.
- Record evidence and rationale for every decision.

## Documents
- [GLAFIRA Mother Desktop — product and engineering specification](docs/architecture/GLAFIRA_MOTHER_DESKTOP.md)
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
- [Architecture Decision Records and template](docs/architecture/adr/README.md)
- [Local AI Runtime v0.1 — scope, architecture and estimate](docs/architecture/LOCAL_AI_RUNTIME_V0_1_PLAN.md)
- [Privacy-graded telemetry specification](docs/architecture/PRIVACY_TELEMETRY_SPEC.md)
- [Model weights and runtime license ledger](docs/architecture/MODEL_LICENSE_LEDGER.md)
- [Local-first synchronization semantics](docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md)
- [Architecture proposals — research update (2026-12-04)](ARCHITECTURE_PROPOSALS_RESEARCH_2026-12-04.md)
- [Visual design system & UI architecture proposal (research only)](docs/design/DESIGN_SYSTEM_PROPOSAL.md)
- [Design token scaffold](docs/design/tokens.json)
- [Software dependency ledger](docs/dependencies/dependency-ledger.csv)
- [WS13 External Kadrovik — OSINT Product](docs/products/KADROVIK_EXTERNAL_OSINT.md)
- [WS14 Internal Kadrovik — Network Workforce Orchestrator](docs/architecture/NETWORK_WORKFORCE_ORCHESTRATOR.md)
- [WS15 Token Economy and Settlement](docs/economy/TOKEN_ECONOMY.md)
- [WS16 Kadrovik B2B Campaign Platform](docs/products/KADROVIK_B2B_CAMPAIGNS.md)
- [Roadmap](MASTER_ROADMAP.md)
- [Subproject breakdown](SUBPROJECTS.md)
- [OSS candidate catalogue](OSS_COMPONENT_CATALOG.md)
- [Audit standard](AUDIT_STANDARD.md)
- [License policy](LICENSE_POLICY.md)
- [Component selection process](COMPONENT_SELECTION.md)

## Current phase
Accepted v0.1 Core/Android baseline → reconcile remaining owner decisions → implement one end-to-end Android ↔ Core vertical slice → evidence-gated hardening.

Entries in the OSS catalogue remain research candidates and are not approved by listing. The v0.1 selections explicitly recorded in ADRs are accepted only within their stated scope and conditions. The project's own license is **TBD**, pending an explicit decision and legal review. No production-readiness or compatibility claim is made.

## Help design the architecture

**Everyone is invited to contribute.** The architecture is at an open research stage. We want practical proposals, not just endorsements of the technologies already listed here.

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

The proposed two-tier operating model, local intent contracts, offline behavior, security boundaries, acceptance tests and development alternatives for WS01–WS16 are documented in [Phone + Server Hybrid Architecture](docs/architecture/PHONE_SERVER_HYBRID_ARCHITECTURE.md). The phone remains local-first and useful offline; server processing is optional, selective and context-minimized. This remains a proposal pending owner decisions and benchmarks.

- [Architecture Audit 01 — platform boundaries and MVP reconciliation](docs/architecture/ARCHITECTURE_AUDIT_01_PLATFORM_MVP_RECONCILIATION.md)
