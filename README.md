# GLAFIRA Open Source

**Status: proposal for independent audit.** This is a new project to be designed from the ground up. Its structure and candidate technologies are drafts, not approved implementation decisions.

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
- [Project vision](PROJECT_VISION.md)
- [Master architecture proposal](MASTER_ARCHITECTURE.md)
- [Roadmap](MASTER_ROADMAP.md)
- [Subproject breakdown](SUBPROJECTS.md)
- [OSS candidate catalogue](OSS_COMPONENT_CATALOG.md)
- [Audit standard](AUDIT_STANDARD.md)
- [License policy](LICENSE_POLICY.md)
- [Component selection process](COMPONENT_SELECTION.md)

## Current phase
Scope validation → independent audit → OSS research → security/license/platform/performance/cost review → architecture decisions → implementation.

All listed projects are research candidates only. None is approved merely by appearing in the catalogue. The project's own license is **TBD**, pending an explicit decision and legal review. No production-readiness or compatibility claim is made.
