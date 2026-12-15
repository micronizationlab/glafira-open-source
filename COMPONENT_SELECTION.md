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


## Decision record — Android chat cryptography (2026-12-14)

**Capability:** HPKE device-key wrapping, per-conversation content-key envelopes and authenticated message encryption for ADR-0020.

**Selected component:** Google Tink Android `1.24.0` (`com.google.crypto.tink:tink-android`), Apache-2.0. Upstream release and Maven metadata are pinned in #591. Tink Android supports API 24+ and Java 11+; GLAFIRA targets minSdk 26 / Java 17. Tink's own documentation notes Android is tested on Google's internal infrastructure, so the project retains explicit emulator/device instrumentation gates.

**Why this ready-made block:** Tink already provides the exact HPKE parameter suite required by the accepted contract (DHKEM X25519 / HKDF-SHA256 / AES-128-GCM), a no-prefix variant for the contract's separate 32-byte encapsulated-key field, AEAD primitives, Tink protobuf keyset serialization and explicit Android Keystore AEAD integration. The implementation uses these APIs rather than writing X25519, HKDF, AES-GCM, nonce handling or custom key serialization.

**Alternatives reviewed:**
- Signal `libsignal`: rejected for this Apache-2.0 project; upstream license is AGPL-3.0 and upstream does not support use outside Signal.
- libsodium: maintained low-level cryptographic primitives, but it does not provide the exact Tink protobuf keyset/envelope contract or Android Keystore keyset lifecycle; selecting it would require more GLAFIRA-owned protocol composition.
- Android Keystore alone: useful for protecting local symmetric master keys, but it is not the HPKE implementation required for device-to-device key wrapping.
- Custom cryptography: rejected by ADR-0020.

**Integration boundary:** `TinkChatCrypto` is the narrow Kotlin adapter. Core Lite receives only Tink public keysets and opaque ciphertext/envelopes; it never receives plaintext, private keys, private keysets or content keys. Local private keysets are encrypted with non-exportable Android Keystore AES-256-GCM and stored under `noBackupFilesDir`; missing/invalidated Keystore keys fail closed. Key versions are additive so historical private keys remain available for historical envelopes.

**Acceptance gates:** exact Gradle lock/verification metadata and transitive-license review; contract fixture interoperability; HPKE wrong-context/wrong-device/tamper tests; message AAD/tamper tests; Android Keystore persistence/reload/rotation/fail-closed instrumentation; API 26+ and API 35/36 coverage. Selection does not itself constitute production security sign-off.
