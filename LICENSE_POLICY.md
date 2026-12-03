# License Policy

**Project license: TBD. This document does not grant or select a license.**

## Project-level decision
The repository owner must explicitly choose a license after considering distribution, contribution model, patent provisions, compatibility with third-party dependencies and legal advice. Until then, do not add a LICENSE file or claim MIT, Apache-2.0 or another license.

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
