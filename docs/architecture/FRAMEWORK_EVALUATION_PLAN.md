# Framework and Platform Evaluation Plan

**Status:** evaluation plan only. No framework is selected or approved.

## Evaluation sequence

1. Freeze product/platform requirements and minimum supported device class.
2. Identify at least two credible alternatives for each major capability, plus defer/build-nothing.
3. Verify exact upstream repositories, versions, release activity, direct/transitive licenses and security posture.
4. Build the smallest representative proof of concept for the target platforms.
5. Record measurements and limitations in an ADR.
6. Present the decision to the owner. Do not convert a candidate to accepted status without explicit approval.

## UI and shared client logic (WS09)

Candidates to compare:
- Kotlin Multiplatform + Compose Multiplatform;
- Kotlin Multiplatform domain logic with native SwiftUI on iOS;
- Flutter;
- Tauri + web UI for a separate desktop/admin surface only.

Do not assume one framework must serve every platform. Compare the same representative screens: Agent Status Card, Approval Dialog, quota/status display and Recovery Banner.

Required evidence:
- Android TalkBack and accessibility semantics;
- iOS VoiceOver, Dynamic Type/accessibility sizes, focus order and native navigation;
- keyboard/switch access, reduced motion and contrast;
- 360dp mobile layout and desktop scaling;
- startup, frame stability, memory, package size, OS integration and update behavior;
- developer workflow, testability, dependency/license footprint and long-term maintenance.

A single-screen spike is evidence for a decision, not proof of whole-application WCAG conformance.

## Design token toolchain

Style Dictionary is a candidate generator, not a framework decision. Before enabling code generation:
- approve the token schema and semantic token vocabulary;
- define light/dark values and validated contrast pairs;
- define output formats and ownership of generated files;
- verify the exact Style Dictionary version and license;
- demonstrate deterministic output from a clean environment;
- ensure generated Kotlin/Swift/CSS targets actually exist and are selected.

Generated code must never be hand-edited. CI should compare generated output with committed output or publish a reviewable artifact/PR; it must not push directly to main.

## AI runtime and routing (WS01/02)

Evaluate llama.cpp and alternatives against the minimum device profile, model formats, quantization, context/KV cache, thermals, battery, OOM behavior, platform packaging and model licenses. Evaluate LiteLLM as an optional server/proxy tier, not as an assumed mobile sidecar. Compare a thin client-side provider abstraction for mobile.

Cloud fallback must remain opt-in and must not transmit prompts, memory or tool payloads without explicit owner authorization.

## Memory and retrieval (WS03)

Evaluate PostgreSQL-backed server memory/retrieval as the authoritative Stage 1 path. Evaluate SQLite + FTS5 only for explicitly permitted client-local cache, drafts or bounded offline data; it must not become an independent local Mother memory authority. Compare sqlite-vec and LanceDB only against measured requirements and verified target support. Application/OS-level encryption and key management must remain outside the database extension.

## Voice (WS10)

Evaluate speech-to-text and text-to-speech independently. whisper.cpp and Piper are candidates only. Audit engine code, model/voice weights and download/update provenance separately. Verify repository lineage and exact licenses before any packaging.

## Sync and backup (WS07/08)

Define sync and backup contracts independently. Compare Syncthing and platform-native alternatives for sync; compare Restic and alternatives for backup. Verify iOS background constraints, Android distribution/maintenance, process/CLI packaging, restore verification, encryption and license obligations.

## MCP and integrations (WS05)

MCP is protocol interoperability, not an authorization boundary. Compare official SDKs and direct adapters. The authoritative Core must validate identity, permissions, exact arguments, target resources, approval scope and sandbox policy at execution time.

## Required ADR output

Every selected framework or material dependency must have an ADR with alternatives, evidence, exact version, license/SBOM findings, platform results, performance results, owner approval and an exit strategy.


## Runtime abstraction and local resource governance (WS02)

Evaluate a backend-neutral lifecycle contract before selecting an engine. Compare candidates on the same model/artifact and minimum physical device where possible: load/unload, generation/streaming, cancellation, memory/KV-cache, ABI/package size, native crash behavior, thermals, battery, supported operators/formats, maintenance and exact licenses. llama.cpp is a candidate for an Android spike, not a pre-approved production choice; ONNX Runtime is not rejected categorically. MLX/Core ML are Apple-specific candidates and must be evaluated separately.

The Local Resource Governor remains a WS02 policy contract with WS09 OS adapters. Evaluate deterministic resource admission/degradation and lifecycle behavior under low RAM, thermal pressure, low battery, backgrounding and process death. Do not add a new workstream or standalone service until an ADR proves a separate boundary is needed.

## Key management and privacy

Define a KeyVault abstraction in WS06. Compare platform-backed key APIs per OS and document non-exportability, backup/recovery, key invalidation, rotation and device migration. Business modules must not access raw key bytes. Apply PRIVACY_TELEMETRY_SPEC.md to logs, metrics, traces and crash reports.

## Model artifact terms

Review model weights, tokenizers, adapters, quantized derivatives and voice assets independently from runtime code. Use MODEL_LICENSE_LEDGER.md; exact revision and distribution mode are mandatory inputs to any model approval.


## Explicit GLAFIRA AI HUB separation for WS09

Do not copy, rename, wrap or port UI implementation from GLAFIRA AI HUB into this repository by default. Treat AI HUB screenshots, interaction patterns and lessons as research inputs only. Any proposed reuse requires a separate source/provenance and license audit, architecture/security review, dependency review and isolated proof-of-concept demonstrating that the reused code does not import AI HUB technical debt or runtime assumptions. The Open Source UI is designed and validated independently. Compare Compose Multiplatform, shared KMP domain logic with native SwiftUI, Flutter and other viable options against the same Android/iOS accessibility, lifecycle, performance and packaging tests. No framework is selected by this rule.
