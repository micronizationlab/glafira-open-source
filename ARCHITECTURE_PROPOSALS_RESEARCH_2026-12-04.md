# Architecture Proposals — Research Update

**Date:** 2026-12-04  
**Status:** Community research proposal for technology candidates. NOT audited. NOT accepted.  
**Design exception:** The earlier visual-design proposal in section 14 is superseded for identity and light-theme token decisions by the owner-approved [GLAFIRA Visual Design System](docs/design/DESIGN_SYSTEM_PROPOSAL.md) and [starter tokens](docs/design/tokens.json). The visual direction, flower identity and initial light-theme token values are approved. This does not approve a production UI framework, third-party package, font, icon pack, chart library, third-party ICQ asset, project license or legal/trademark claim.  
**Decision rule:** Every technology candidate remains unapproved until its exact upstream repository, version, license, platform support, maintenance and security posture are verified, and the owner explicitly accepts the relevant decision block.

This document consolidates the research corrections discussed in the workstream issues. It does not select the final project license, approve dependencies, or authorize implementation.

## 1. Inference core and provider routing (WS01/02)

### llama.cpp
Candidate for local GGUF inference across desktop and mobile targets. Verify exact upstream version, build support per platform, model/quantization compatibility, maintenance and MIT license text before adoption.

### LiteLLM
LiteLLM is a Python proxy/router; it must not be assumed suitable as an embedded Android/iOS sidecar. Evaluate it for an optional self-hosted/server tier. For mobile, compare a thin provider abstraction in shared Kotlin/Rust code with lightweight alternatives. Verify the license split between core and any commercial or separately licensed features.

### Device-aware model tiers
Select models by measured RAM, context length, KV cache, quantization, thermal throttling, battery and OOM behavior. Parameter-count suggestions such as 3B are dated benchmark hypotheses, not guarantees. Test on the weakest supported devices.

Cloud fallback must be opt-in and must not transmit private prompts, memory or tool payloads without explicit owner authorization.

## 2. Memory and knowledge storage (WS03)

An earlier assumption that LanceDB has established Kotlin/Java bindings and a supported embedded Android/iOS deployment path is withdrawn. Verify official SDK coverage for the exact release; mobile use may require custom FFI and additional maintenance.

Compare:
- **sqlite-vec** as a mobile/local SQLite-based candidate. Verify current license, maturity, ANN capabilities, filtering, persistence and production suitability.
- **LanceDB** for desktop/self-hosted use. Verify exact Apache-2.0 license/version and platform support.

Neither candidate should be assumed to provide application-level encryption at rest by default. Define encryption and key handling at the application/OS layer. Threat modeling must distinguish a locked-device attacker from an attacker with an unlocked authenticated session. Do not pass encryption keys into the vector database.

## 3. Integration Hub / MCP (WS05)

MCP is a protocol candidate, not a security boundary and not an approved implementation. Verify current SDK availability, supported languages, exact package licenses, authentication and transport behavior.

- Local stdio works offline only when the server and all dependencies are available locally.
- Approval for side-effecting actions must bind to the exact tool call, arguments and target resources, not merely the tool name.
- Read-only calls can still expose sensitive data; scope and data classification apply.
- Local servers require least privilege, sandboxing where practical, audit logging, revocation and prompt-injection defenses.
- Ecosystem coverage may be limited for niche or legacy systems; adapters/direct integrations may still be needed.

## 4. Identity and key management (WS06)

**Cryptographic design discrepancy requiring resolution:** the newer draft describes a Master Key derived directly from the owner's passphrase. The previously published security correction proposed a random high-entropy Master Key (data-encryption key) wrapped by a key derived from the passphrase with Argon2id. These are not equivalent. The baseline for review in this document is the latter: random DEK + Argon2id-derived wrapping key. Do not silently substitute one design for the other.

- Keep device-bound protection separate: Android Keystore, Apple Keychain/Data Protection (with Secure Enclave-backed ECC keys where appropriate), and Windows DPAPI/CNG.
- Do not claim Secure Enclave stores arbitrary symmetric secrets. Use supported Keychain storage and/or Enclave-backed asymmetric wrapping.
- Benchmark Argon2id parameters on the weakest supported device; document memory/time trade-offs and denial-of-service limits.
- Specify device loss/revocation, passphrase change, compromise response, offline recovery and the consequences of losing the passphrase plus all trusted devices. No service-controlled backdoor.
- Verify libsodium license/version and exact algorithm/API choices before implementation.

## 5. Backup and synchronization (WS08)

License corrections:
- **Syncthing: MPL-2.0**, not MIT.
- **Restic: BSD-2-Clause**, not MIT.

Verify exact upstream versions and license texts. Review MPL file-level copyleft implications, including whether a component is used as a separate process or modified/embedded.

Platform constraints requiring verification:
- Syncthing has no official iOS client; continuous background sync must not be assumed. Consider foreground-only operation or native alternatives such as CloudKit / File Provider.
- Verify current Android app maintenance/discontinuation status and community-fork health before choosing a client.
- Restic is Go-based. Desktop CLI integration is comparatively straightforward; mobile embedding (including gomobile) may increase size and maintenance burden.

Define a platform-neutral sync/backup contract first, then select platform-specific implementations behind it. Syncthing + Restic may fit desktop/self-hosted better than the mobile tier.

## 6. Client UI (WS09)

Compose Multiplatform (CMP) is a candidate for shared Android/iOS/desktop UI; verify exact Apache-2.0 license and current platform maturity. Tauri + Kotlin Multiplatform can create separate UI stacks and remains an alternative, not an assumed combined architecture.

Two trade-offs require evidence:
- **iOS accessibility:** test VoiceOver, Dynamic Type, semantic traits and navigation against project requirements. Historical gaps are a hypothesis to verify, not a blanket claim about current releases.
- **Desktop packaging:** measure JVM/runtime packaging, startup time, binary size and update behavior.

Suggested proof of concept: implement one agent-status card and one approval dialog in CMP-iOS and native SwiftUI/UIKit; compare VoiceOver behavior and implementation/maintenance cost. If required accessibility parity is a hard gate and CMP fails it, evaluate native SwiftUI for iOS.

## 7. Voice (WS10)

- **whisper.cpp** remains an offline speech-to-text candidate; verify exact upstream version, platform builds, model compatibility and MIT license.
- **Piper** remains unapproved pending repository lineage and license verification. Verify the exact successor repository/version and whether GPL-3.0 applies.
- Engine license and model/voice-weight license are separate. Audit provenance and terms for every model.
- Define model download/update, integrity verification, storage, lifecycle, memory and thermal management.

## 8. Observability and quality (WS11)

OpenTelemetry and Kermit remain candidates; verify exact versions, platform SDK maturity, overhead and Apache-2.0 license texts.

Correction: OpenTelemetry does not provide a built-in SQLite exporter by default. Local persistence requires a separately implemented adapter/exporter using the appropriate interfaces.

Privacy baseline for evaluation:
- Redact/minimize data before it reaches loggers, spans, metrics, exporters, queues or persistent storage.
- Default telemetry is content-free. Never log API keys, tokens, passwords, encryption keys, raw prompts/responses, memory contents or tool payloads.
- Prefer schema allowlists and data minimization; hashing is not automatically anonymization.
- Local telemetry by default; external exporters are explicit opt-in.
- Owner-unlocked debug mode is time-limited and never disables secret redaction.
- Define storage protection, retention, rotation, purge and performance tests.

## 9. Candidates argued against

These are evaluation cautions, not permanent bans:
- Electron may be too heavy for the intended resource profile.
- Client-server vector databases (Milvus, Qdrant-as-server, pgvector) may not fit the personal mobile tier.
- LangChain may be excessive as the orchestration backbone; compare a smaller owned DAG executor.
- Cloud telemetry (for example, hosted error/observability services) must not be enabled by default; consider only explicit opt-in with redaction.

## 10. Owner decision blocks — to be answered one by one

1. Is iOS accessibility parity a hard gate?
2. Is the eventual project license compatible with copyleft components such as MPL-2.0 and potentially GPL-3.0?
3. What is the weakest supported device RAM/thermal class?
4. Is cross-device synchronization a v1 requirement or a later phase?
5. Is permanent data loss acceptable if the owner loses the passphrase and all trusted devices?

These questions will be presented separately. No answer is implied by this document.

## 11. Verification requirements

Every [VERIFY] claim must be checked against the exact upstream repository, release/version, license file and relevant platform documentation. Record evidence and review date. A component cannot move from research candidate to accepted dependency based only on this document or a community comment.

## 12. Decision status

No candidate is pre-approved. The project's own license remains **TBD**. No LICENSE file or license compatibility decision is implied. Implementation choices will be updated only after the owner explicitly accepts or rejects each decision block.


## 13. Design system and visual foundation (WS09.05)

Design is a system-level concern affecting security, trust, accessibility and operational clarity; it is not merely visual decoration. Establish the platform-independent design foundation before selecting the final UI framework.

### Required artifacts
- `BRAND.md`: identity rules, logo/flower usage, brand-green policy and prohibited visual patterns.
- `DESIGN_PRINCIPLES.md`: information-first hierarchy, status clarity, owner authority, and explicit local/cloud transparency.
- `docs/design/tokens.json` and `docs/design/tokens.schema.json`: owner-approved light-theme starter tokens and their enforced schema contract; dark-theme tokens and generated platform outputs remain follow-up work.
- `components/`: behavioral/visual contracts for StatusChip, ApprovalCard, TaskCard, AgentCard, ModelBadge, QuotaMeter, MemorySnippet, TraceRow, ErrorBanner and RecoveryBanner.
- `platforms/`: adaptation rules for Android, iOS, Windows Desktop, Windows Agent and web/admin.
- `accessibility/`: WCAG 2.2 AA target contract, screen-reader labels, focus/navigation policy, reduced motion and Dynamic Type.
- `qa/`: design review checklist and accessibility test plan.

### Visual and interaction constraints
- Treat brand green as identity, never as a synonym for success.
- Communicate every state using icon + text + semantic token; never rely on color alone.
- Make owner approval, revoke, pause and restore actions visually explicit and distinguishable.
- Distinguish local model, cloud provider, offline, quota and recovery states.
- Use monospaced typography for diagnostics, IDs, token counts and trace data.
- Design mobile-first for approximately 360dp width, then adapt to multi-pane desktop layouts.
- Define dark/light themes, contrast, focus visibility, touch targets and reduced-motion behavior.

### Candidate ecosystem (not approved)
- Kotlin-centered: Compose Multiplatform + Material 3; Vico charts; Lucide/Tabler/Phosphor icon families; Inter and JetBrains Mono fonts; Style Dictionary for token compilation.
- Flutter alternative: Flutter Material 3/Cupertino; fl_chart; the same icon/font families where license and packaging checks pass.
- Tauri desktop/admin alternative: Tauri with Radix UI, shadcn/ui and Tailwind CSS; Lucide; Recharts, Chart.js or TanStack Table where required.

All exact versions, upstream repositories, direct/transitive licenses, asset terms and platform support require verification. Do not infer a license solely from a package name or ecosystem convention. Fonts, icon packs, illustrations, logo/flower-derived marks and voice/model-like assets require provenance records and independent rights review.

### Accessibility and framework decision gate
iOS accessibility parity is an evidence gate, not an assumption. A Compose Multiplatform spike must test VoiceOver, Dynamic Type, semantic roles/labels, focus and navigation. If CMP fails the required accessibility bar, evaluate native SwiftUI for iOS while sharing domain logic through KMP. Flutter must be assessed for native integration, binary size, accessibility and plugin-license risks. Tauri must not be treated as the primary mobile strategy without production-grade mobile evidence.

### Comparative design spike
Implement one representative screen in each viable candidate stack, including an agent task card, status chip, quota meter, local/cloud model badge, approval dialog and recovery banner. Test light/dark themes, screen-reader labels, reduced motion and 200% zoom / Dynamic Type. Compare accessibility, performance, binary size, native integration, maintenance cost and license compatibility. Record reproducible evidence before framework selection.

### Asset provenance ledger
For each icon, font, illustration and identity asset record source, exact version, license, attribution requirements, permitted usage and platforms. MIT, Apache-2.0, ISC, SIL OFL and CC0 are acceptable candidate license families for initial screening, not blanket approval: verify exact terms and compatibility with the eventual project license. Logo/flower-derived identity marks require provenance and trademark/derivative-work review; an icon library license does not automatically clear a brand mark.

### Status
This research section is superseded for visual identity and starter-token decisions by `docs/design/DESIGN_SYSTEM_PROPOSAL.md` and `docs/design/tokens.json`. The visual direction, flower identity and initial light-theme token values are owner-approved. This research update still does not approve a production UI framework, third-party visual asset, font, icon pack, chart library or project license.

## 14. Detailed visual design and shared UI strategy (WS09.05 / WS09.06)

An earlier community proposal was superseded for visual identity and starter-token decisions by the owner-approved [GLAFIRA Visual Design System](docs/design/DESIGN_SYSTEM_PROPOSAL.md) and [starter tokens](docs/design/tokens.json). The bullets below are retained only as historical research context; they must not override the approved direction or imply that a UI framework has been selected.

Key additions:
- The owner-approved visual direction is a light-gray canvas, white surfaces, ICQ 2003-inspired friendliness, restrained Apple/macOS gloss and the original green glossy five-petal GLAFIRA flower.
- The initial light-theme token values are owner-approved in `docs/design/tokens.json`; CI validates the supported schema subset, exact eleven palette-bound contrast fixtures and calculated contrast thresholds. Dark-theme mappings and rendered-platform accessibility evidence remain follow-up work.
- Explicit semantic states include Active/Ready, Waiting/Attention, Error/Danger, Offline/Neutral, persistent Recovery Required and Quota Exhausted.
- Local Model, Cloud Provider, Offline Mode and Syncing require visible locality/status indicators.
- No production UI framework is selected for Android or iOS. Compose, Flutter, Tauri, KMP and native UI approaches remain candidates for the framework evaluation plan; Compose in the archived flower source is not a production toolkit decision.
- Candidate components/assets include Material 3, Vico, fl_chart, Recharts/Chart.js, TanStack Table, Lucide/Tabler/Phosphor, Inter, JetBrains Mono and Style Dictionary. All exact versions, licenses and asset provenance remain [VERIFY].
- Required design artifacts include brand/principles docs, JSON tokens, component contracts, WCAG/accessibility contract, QA materials and an asset ledger.
- The proposed two-day iOS Accessibility Spike must test VoiceOver, Dynamic Type, nested scrolling, modal focus, contrast, non-color cues, reduced motion, performance and binary size. Two days is an estimate only.
- UI security requirements include default PII/secret redaction, exact-action approval prompts, accessible alternatives to hold-to-confirm, and persistent recovery visibility.
- WS09.06 is expanded to platform-neutral domain/use-case models, typed networking/serialization, state/event contracts, locality metadata, approval request models, OS capability interfaces and token bindings. Presentation state is never a security boundary.

The visual philosophy, GLAFIRA flower identity and initial light-theme token values are owner-approved in `docs/design/`. This research update does not approve a production UI framework, third-party package, font, icon pack, chart library, third-party ICQ artwork, asset rights or project license. WCAG 2.2 AA remains a target complemented by native assistive-technology testing; a single spike cannot prove full-product compliance.
