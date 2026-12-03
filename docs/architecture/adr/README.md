# Architecture Decision Records

Store one ADR for each material architecture, dependency, security, platform, data-format, or deployment decision.

## Lifecycle

- **Proposed:** alternatives and evidence are being gathered.
- **Accepted:** owner decision recorded; implementation may proceed subject to stated conditions.
- **Rejected:** not selected; retain rationale to avoid repeating the same evaluation.
- **Superseded:** replaced by a later ADR; link the successor.

Never infer acceptance from a merge, dependency declaration, package directory, or candidate catalogue entry.

Use [0000-template.md](0000-template.md). Record exact component versions and direct/transitive license findings. Link validation evidence, issues, and implementation PRs.


## Mandatory decision quality checklist

Every material ADR must include:
- at least two viable alternatives where they exist, plus defer/do nothing;
- rejected alternatives and the specific evidence/reason for rejection (not merely a preference statement);
- exact upstream repository, version/revision, platform support and license/usage terms;
- security, privacy, accessibility, resource, battery/thermal, maintenance and total-cost consequences;
- reproducible proof-of-concept or benchmark method, including hardware and workload;
- migration/exit strategy, compatibility impact and explicit owner decision.

For model-backed features, the runtime license and model-weight license are separate review items. See MODEL_LICENSE_LEDGER.md. A proposed ADR or merged research document is not approval to add a runtime dependency or distribute weights.
