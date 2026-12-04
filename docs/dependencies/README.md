# Dependency provenance

The Android smoke-test module's direct build and instrumentation dependencies are recorded in dependency-ledger.csv and glafira-android-smoke.cdx.json.

The current CycloneDX file is a manually curated direct-dependency inventory. It is not yet a complete resolved transitive SBOM. Before distributing a release, generate a full SBOM from the resolved Gradle dependency graph, include plugin/build-tool dependencies, verify checksums and licenses, and record human review. "License metadata verified" is not legal approval.