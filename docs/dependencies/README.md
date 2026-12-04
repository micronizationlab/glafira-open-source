# Dependency provenance

The [MVP Glue Pack and Deferred Component Register](GLUE_PACK_MVP.md) consolidates proposed components and the stage gates that trigger their re-evaluation. It is a candidate register, not an installation manifest or implementation claim. Architecture choices remain governed by ADR-0001–0008.

The Android smoke-test module's direct build and instrumentation dependencies are recorded in `dependency-ledger.csv` and `glafira-android-smoke.cdx.json`.

The current CycloneDX file is a manually curated direct-dependency inventory. It is not yet a complete resolved transitive SBOM. Before distributing a release, generate a full SBOM from the resolved Gradle dependency graph, include plugin/build-tool dependencies, verify checksums and licenses, and record human review. "License metadata verified" is not legal approval.

Only dependencies actually selected and resolved to exact versions belong in `dependency-ledger.csv`. Deferred candidates stay in `GLUE_PACK_MVP.md` until a stage gate, technical proof and required approval justify adoption.
