# Architecture Proposals — Research Update

**Date:** 2026-12-04  
**Status:** Community research proposal. NOT audited. NOT accepted.  
**Decision rule:** Every candidate remains unapproved until its exact upstream repository, version, license, platform support, maintenance and security posture are verified, and the owner explicitly accepts the relevant decision block.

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
