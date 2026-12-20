# Targeted OSS review — 2026-12-20

**Status:** research evidence only; no runtime dependency is selected or approved.
**Base:** `ec18238a3b74daf99621fc430fe215100c22a716`
**Scope:** targeted review of OSS compliance automation, runtime diagnostics, and authorization-policy tooling.
**Boundary:** no source archives, binaries, model weights, experimental subprojects, CI gates, or runtime dependencies are added by this record.

## Executive decision

1. **ScanCode Toolkit 33.0.0 — strongest immediate evaluation candidate.** Run a bounded, non-blocking comparison against the current SBOM/license evidence pipeline. It offers file-level license/copyright detection and package/lockfile parsing. It is not yet approved as a required CI gate or bundled runtime.
2. **OSS Review Toolkit (ORT) — evaluate after ScanCode baseline.** ORT can orchestrate dependency analysis, scanning, policy evaluation and reporting, but its current operational footprint is material: Java 25 and a recommended 8 GiB heap / 4 CPU cores. It is a CI/release engineering tool, not an application dependency. Verify the exact GitHub release/tag and artifact provenance before pinning; release mirrors and project meeting notes do not replace upstream release evidence.
3. **Perfetto v59.1 — good diagnostics candidate.** Evaluate as an opt-in developer/CI diagnostic for Android and desktop performance investigations. Do not ship its tracing daemons or enable continuous tracing by default. Trace data can contain sensitive process, timing, memory and application information; define local storage, redaction, retention and export consent first.
4. **Cedar 4.16.0 — already present in the existing second-pass portfolio.** Do not add a duplicate catalogue entry. Its Apache-2.0 Rust policy engine is suitable for a non-authoritative policy-matrix proof of concept only. It must not become a second identity/authorization authority or replace the Core's final permission check.
5. **Docling — explicitly excluded.** The existing 2026-12-18 screening record says Docling and Tesseract remain omitted under the owner-specified exclusion in `BLOCK_REGISTRY.md`. This review does not reopen that exclusion.

## Candidate evidence and disposition

| Candidate | Upstream | Current evidence observed | License / provenance notes | GLAFIRA disposition |
|---|---|---|---|---|
| ScanCode Toolkit 33.0.0 | https://github.com/aboutcode-org/scancode-toolkit | PyPI release 33.0.0 published 2026-12-01; PyPI reports Trusted Publishing provenance for source and wheel. Python >=3.10; project classifiers include Windows and Python 3.12+. Source sdist: 7.3 MB, SHA-256 `f8321f3347e97b33ea1e3956b60742be93ac8d9913859c7a58f0eaee800f1800`; universal wheel: 3.8 MB, SHA-256 `c6cfaccc57428c05ef73d45aaec393c219eace21f8fbc7f179244f5d108aa055`. | Toolkit software is Apache-2.0; reference data is CC-BY-4.0; bundled third-party code/data include additional permissive and copyleft licenses documented in .ABOUT files. Do not treat the top-level license as the license of every embedded item. | **POC candidate, priority P1.** Compare file-level findings against existing Gradle/Cargo/npm lockfile, CycloneDX, notices and license-evidence workflow. Prefer isolated CI job with pinned hash/provenance; no release gate until false-positive/false-negative and license-data attribution review. |
| OSS Review Toolkit | https://github.com/oss-review-toolkit/ort | Project release stream includes 99.x in Nov 2026; upstream README documents Linux/Windows/macOS support and requires Java 25 for current binaries. Recommended sizing is 8 GiB JVM heap and at least 4 CPU cores. | Repository LICENSE is Apache-2.0. ORT analyzes package-manager dependencies and supports scanner/evaluator/reporter workflows; each scanner and external tool retains its own license and operational requirements. | **POC candidate, priority P2.** First assess whether it adds coverage beyond current scanners and curated SBOM. Run in a separate optional workflow; do not place on every PR until runtime and runner cost are measured. Exact upstream release asset/hash remains unpinned. |
| Perfetto v59.1 | https://github.com/google/perfetto | Upstream v59.1 release dated 2026-10-27; project describes Android/Linux system tracing and SDK/UI/Trace Processor support on Windows and macOS. | Top-level license is Apache-2.0, but repository license text contains file/path-specific third-party license exceptions; preserve per-file notices when redistributing. | **POC candidate, priority P1.** Use existing upstream tools for manually initiated profiling first. Test Android traces and Windows Trace Processor workflow; no permanent background tracing, no telemetry upload, no bundled daemon in product. |
| Cedar 4.16.0 | https://github.com/cedar-policy/cedar | Cedar 4.16.0 announced 2026-12-16; Rust crate documentation exposes policy evaluation, schema validation and optional WASM feature. | Apache-2.0. Review exact crate features and transitive dependencies before a POC. | **Already catalogued; no duplicate entry.** Optional non-authoritative policy test harness only, after mapping GLAFIRA's existing permission matrix. Core remains final authority. |
| Docling | https://github.com/docling-project/docling | Existing portfolio-wide screening record explicitly excludes it. | MIT metadata for package does not override the existing scope exclusion or transitive/optional dependency review. | **Do not pursue.** Owner exclusion remains in force. |

## Why ScanCode and ORT are not interchangeable

- ScanCode performs content-oriented scanning: it inventories files, extracts archives and text, detects license/copyright notices, identifies packages and emits JSON/SPDX/CSV/HTML reports. This can reveal embedded or copied source that lockfile-only analysis misses.
- ORT is a broader compliance orchestration toolkit: it analyzes dependency managers, can invoke scanners, evaluates policy and produces reports. It may consolidate workflow, but its Java/runtime requirements and external scanner requirements need measurement.
- They should be compared on the same fixed fixture and repository snapshot. Running both unconditionally in every PR would duplicate work before incremental value is demonstrated.

## Recommended bounded evaluation plan

### P1 — ScanCode
- **First acquisition candidate: source sdist only**, `scancode_toolkit-33.0.0.tar.gz` (7.3 MB), SHA-256 `f8321f3347e97b33ea1e3956b60742be93ac8d9913859c7a58f0eaee800f1800`. Validate its PyPI Trusted Publishing attestation before use.
- The universal wheel is 3.8 MB (SHA-256 `c6cfaccc57428c05ef73d45aaec393c219eace21f8fbc7f179244f5d108aa055`). Do not fetch it for source review; it is only needed for a later executable POC.
- The license data and index are separate packages in 33.x: `licensedcode_data` 27.5 MB (SHA-256 `9f639561fa3977cce920f033f6244da4f69833cdfe4cc12dfc1bbbc94ac4a285`) and `licensedcode_index` 92.2 MB (SHA-256 `bf2351cf7ccdb5d6698b89d3fb156373fcc83cc01a92e7294758b2462d1d5004`). **Do not acquire these large datasets until the source review confirms a POC is justified.**
- Run against a fixed, small fixture containing representative Gradle, Cargo, npm and vendored/source-archive cases; do not scan or upload private workspaces.
- Compare detections with current license evidence and manually adjudicate discrepancies.
- Capture CPU, wall time, peak memory, output size, false positives and missed notices.
- Keep the job advisory/non-blocking until policy and precision are reviewed.

### P1 — Perfetto
- Start with upstream prebuilt tools for developer-triggered Android profiling; do not vendor full source or add a runtime dependency.
- Demonstrate one repeatable trace for app startup, CPU/memory and an identified slow operation.
- Store traces locally as sensitive diagnostics; redact app/user data and require explicit consent before export.
- Verify Windows host analysis workflow before adding any automated CI use.

### P2 — ORT
- First compare supported package managers and reports against the current resolved dependency graph and SBOM.
- Run on a dedicated runner/profile with Java 25; record measured resource use and scanner requirements.
- Confirm exact upstream release, signed/tag provenance and binary checksums before acquisition.
- Integrate only if it finds material coverage gaps or reduces maintenance compared with existing tools.

### P2 — Cedar
- Build a standalone test fixture from the existing Owner/Device/Session/Permission/Operation matrix.
- Compare Cedar evaluation with current Core authorization decisions over allow, deny, stale-session, revoked-device, scope mismatch and policy-revision cases.
- Cedar may help validate policy expression; it must not issue identities, hold authoritative grants, bypass Core checks or make action-bound proof decisions.

## Explicit non-actions

- No dependency manifests, lockfiles, source caches, binary artifacts or model weights changed.
- No new CI required check or security exception created.
- No new authorization service, database, agent runtime, document-ingestion subsystem or tracing daemon introduced.
- No experimental subproject or frozen workstream reopened.
- No license approval is implied by this research note.

## Primary sources

- ScanCode release and artifact provenance: https://github.com/aboutcode-org/scancode-toolkit/releases/tag/v33.0.0 and https://pypi.org/project/scancode-toolkit/33.0.0/
- ScanCode license and data distinctions: https://github.com/aboutcode-org/scancode-toolkit and https://github.com/aboutcode-org/scancode-toolkit/blob/develop/NOTICE
- ORT project, system requirements and supported platforms: https://github.com/oss-review-toolkit/ort
- ORT repository license: https://github.com/oss-review-toolkit/ort/blob/main/LICENSE
- Perfetto v59.1 release: https://github.com/google/perfetto/releases/tag/v59.1
- Perfetto architecture and platform support: https://github.com/google/perfetto
- Perfetto license: https://github.com/google/perfetto/blob/main/LICENSE
- Cedar 4.16.0 changelog and crate license: https://github.com/cedar-policy/cedar/blob/main/cedar-policy/CHANGELOG.md and https://docs.rs/cedar-policy/4.16.0/cedar_policy/

## Review conclusion

The next justified source-acquisition experiment is **only the ScanCode Toolkit 33.0.0 source sdist (7.3 MB, hash pinned above)**, not the runtime wheel, license index/data, or a product integration. Perfetto should be evaluated separately using existing upstream developer tools. ORT should follow only if ScanCode/current tooling leaves a demonstrable compliance gap. Cedar remains a portfolio candidate and Docling remains excluded.
