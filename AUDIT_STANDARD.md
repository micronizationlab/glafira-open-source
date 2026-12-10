# Independent Audit Standard

**Status: proposed protocol.**

## Principles
Independence and conflict disclosure; evidence-based findings; clear distinction between defects, risks, assumptions and questions; traceability from finding to fix and verification; no assumption that “no findings” means “safe”.

## Audit tracks
1. Requirements/WBS: completeness, duplication, ownership, dependencies and acceptance criteria.
2. Architecture: boundaries, failure modes, data ownership, replaceability and migration.
3. OSS components: maturity, maintenance, governance, platform compatibility, API stability and alternatives.
4. Licensing: exact license/version, transitive dependencies, linking/distribution model, notices and attribution.
5. Security/privacy: threat model, secrets, identity, authorization, isolation, prompt injection, supply chain and retention.
6. Performance: representative devices, startup, memory, CPU/GPU, battery, network and concurrency.
7. Autonomy/cost: offline capability, external dependencies, recurring fees, storage and operational burden.
8. Quality/recovery: tests, observability, backup integrity, restore drills, update rollback and compatibility.

## Severity
- **Critical:** exploitable or catastrophic risk; blocks adoption/release.
- **High:** material security, legal, data-loss or reliability risk; resolve before approval.
- **Medium:** significant gap with a practical mitigation and accountable owner.
- **Low:** limited impact or maintainability/documentation improvement.
- **Question:** insufficient evidence; answer before decision.

## Required report
Scope/date; reviewer role and conflicts; evidence and versions; findings with IDs/severity/location; reproduction/evidence; remediation and owner; accept/reject/defer recommendation; residual risks and approval conditions.

## Exit criteria
Critical and High findings must be closed or explicitly accepted by an authorized decision-maker with rationale. License uncertainty blocks distribution decisions. Security and recovery claims require test evidence.
