# Component Selection Process

**Statuses:** Candidate → Under review → Accepted / Rejected. An accepted component may later become Replaced.

## Evaluation dimensions
1. Functional fit and completeness.
2. Maturity, adoption evidence and governance.
3. Release cadence, maintenance responsiveness and bus factor.
4. Security history, vulnerability handling and supply-chain controls.
5. Exact license and compatibility with intended use.
6. Platform and architecture support.
7. Offline/local operation and data residency.
8. CPU, memory, GPU, storage, startup and network requirements.
9. API stability, extension points and integration complexity.
10. Operational complexity, documentation and support.
11. Total cost, including hosting, API usage, storage and maintenance.
12. Replaceability, data export and migration path.

## Required decision record
Component, upstream URL, version/commit; target subproject/capability; alternatives including build-nothing; evidence/date; assessment by dimension; license/security outcomes; limitations/questions; adapter boundary and exit strategy; decision, approver and next review date.

## Rules
- Popularity is not acceptance evidence.
- Prefer the smallest component satisfying the requirement.
- Avoid duplicate products in one layer without a documented reason.
- Keep proprietary/cloud dependencies optional unless justified.
- Reject unacceptable license, security, maintenance or cost risk.
- Reassess on material version, license, ownership or threat changes.

## No premature custom implementation
Before writing a custom subsystem, document the search and compare credible OSS alternatives. Explain why none fits. A custom build is permitted only as an evidence-based decision.
