# License Policy

**Project license direction: Apache-2.0, selected by owner in [ADR-0007 decision 39](docs/architecture/adr/0007-core-server-bridge-security-release-decisions.md). This document does not itself grant third-party rights; publish the repository LICENSE file only after dependency compatibility and notice review.**

## Project-level decision
Apache-2.0 is the selected project-level license direction. Before publishing the LICENSE file or distributing releases, complete exact direct/transitive dependency compatibility, required notices and contribution-process review. The project license does not relicense dependencies, model weights or other third-party artifacts.

## Third-party components
For every dependency:
- Inspect the exact license file and version/tag/commit.
- Review notices, exceptions, additional terms and trademark restrictions.
- Record direct and transitive dependencies and their licenses.
- Distinguish OSI-approved open source from source-available/custom terms.
- Check obligations for modification, linking, network use, distribution, attribution, source disclosure and patents.
- Recheck on upgrades, edition changes and distribution-model changes.

Do not infer licensing from badges or marketing copy. Do not bundle a component before reviewing its intended use. Keep required notices and attribution. Escalate ambiguity or incompatibility for legal review. Maintain an SBOM and provenance record for releases.

Each approval records component/version, exact license, use and distribution modes, obligations, reviewer, evidence and review date. This is operational guidance, not legal advice.


## Model weights and non-code artifacts

Software license review does not clear model weights. Treat runtime code, weights, tokenizer, adapters, quantized derivatives, embedding models and voice assets as separate artifacts with separate terms. Before bundling, redistributing, commercially using or hosting a model, review the exact revision and record allowed use modes, acceptable-use terms, thresholds, attribution, derivative and redistribution restrictions. Use [Model Weights and Runtime License Ledger](docs/architecture/MODEL_LICENSE_LEDGER.md). No model family name alone is sufficient evidence.
\n\n## Contribution certification\n\nThe project adopts DCO 1.1, not a CLA, for external contributions. Every non-merge commit must carry a matching `Signed-off-by` trailer, checked by the repository's required DCO workflow. See [CONTRIBUTING.md](CONTRIBUTING.md) and [ADR-0008](docs/architecture/adr/0008-privacy-backup-remote-access-and-contribution-governance.md). DCO is a contribution-origin certification; it does not replace third-party dependency and asset license review.\n