undefined
# ADR draft — GLF-BLK-032 Chat E2EE implementation

- **Status:** Proposed — owner-selected implementation recorded 2026-12-15; technical evidence gates remain
- **Date:** 2026-12-15
- **Decision owner:** Project owner
- **Related:** ADR-0013, ADR-0020, ADR-0026; RFC 9180; RFC 8032; `docs/governance/UPSTREAM_LICENSE_COMPATIBILITY_AUDIT_2026-12-15.md`

> This is an unnumbered working draft. It records the already accepted wire-level algorithm identifiers but does not select a library, authorize code/dependency changes, or claim a completed E2EE implementation.

## Context and requirements

## Scope boundary with GLF-BLK-020

This ADR governs **message/content encryption, device encryption identities, HPKE key wrapping, nonce/AAD, and E2EE lifecycle**. It does not define transport TLS, pairing-time certificate/SPKI pinning, server endpoint authentication, or TLS provider selection. Those are exclusively covered by the separate GLF-BLK-020 draft. E2EE does not replace authenticated TLS transport.


ADR-0020 requires ciphertext-only synchronization between explicitly enrolled owner-controlled devices. Each conversation has an independent random content key; that key is wrapped separately to each enrolled device's distinct encryption public key. Ed25519 device identity keys are signing-only and must never be repurposed for encryption. A new device receives access only after owner approval. Device revocation rotates keys for future messages; it cannot erase plaintext or keys already retained by the revoked device. An owner-controlled encrypted recovery copy may be retained within the protected backup boundary.

ADR-0026 already fixes the wire-level algorithm identifiers:
- Message content encryption: AES-256-GCM.
- Per-device content-key wrapping: HPKE Base mode using X25519, HKDF-SHA256 and AES-128-GCM.

These are protocol identifiers, not a selected implementation. AES-GCM is an AEAD construction. HPKE (RFC 9180) composes a KEM, KDF and AEAD. They are different layers and are not interchangeable.

Requirements:

- Implement only standardized, reviewed primitives; no custom cryptography.
- Preserve RFC 9180 Base mode suite exactly unless a new owner-approved contract revision is made.
- Separate signing identity, encryption identity, per-conversation content keys, recovery wrapping keys and any transport keys.
- Guarantee nonce uniqueness for every AES-256-GCM key. Define message nonce generation, persistence, collision handling and multi-device behavior; never reuse a nonce with the same key.
- Bind ciphertext to the intended conversation, message, sender/device, algorithm/version and relevant protocol context using authenticated associated data (AAD).
- Wrap each conversation content key independently to each authorized device encryption public key; do not derive encryption capability from Ed25519 signing keys.
- Define rotation, revocation, late/offline devices, recovery, backup restore and loss scenarios.
- Verify Android API 26–32 behavior, including key generation, import/export restrictions and provider availability.
- Verify direct/transitive licenses and notices for the exact implementation selected.

## Decision

**No cryptographic library is selected in this draft.** The protocol baseline remains the existing ADR-0026 wire identifiers pending proof-of-concept and compatibility review. Candidate evaluation must compare Tink, Bouncy Castle, Rust `hpke` crate, and BoringSSL/NSS against the exact required suite and platform constraints.

No implementation may proceed on the assumption that a library supports the complete suite merely because it supports one primitive. In particular, confirm the exact HPKE mode/KEM/KDF/AEAD combination, not only “HPKE support”; confirm AES-256-GCM separately for content encryption; and confirm stable Android API 26–32 behavior.

### Required suite and envelope semantics

- **HPKE:** RFC 9180 Base mode; KEM X25519/HKDF-SHA256; KDF HKDF-SHA256; AEAD AES-128-GCM. Exact registered suite identifiers and test vectors must be copied from the RFC/upstream test corpus into the implementation test plan, not invented.
- **Content encryption:** AES-256-GCM with a fresh unique nonce per encryption under a given conversation content key.
- **AAD:** versioned canonical encoding binds at minimum conversation ID, message ID, sender device ID, content type, algorithm identifiers and protocol version. The canonical byte encoding is not yet specified and must be resolved before implementation.
- **Key separation:** Ed25519 identity/signature keys, device HPKE recipient keys, conversation content keys, recovery wrapping keys and TLS keys are distinct key pairs/material with separate purposes and lifecycles.
- **Per-device wrapping:** each authorized device receives a distinct HPKE envelope for the same current conversation content key; a new device gets envelopes only after owner approval.
- **Rotation:** device revocation rotates the content key for future messages and creates envelopes only for remaining authorized devices. Old ciphertext remains decryptable only by devices that already possess the old key; the system cannot revoke knowledge already copied.
- **Recovery:** recovery copy must be encrypted under an owner-controlled recovery boundary and stored only in the protected backup system. The exact key hierarchy and restore ceremony remain open. Loss of all authorized devices and recovery material means history is unrecoverable, as ADR-0020 already states.

### Nonce uniqueness requirement

A counter-based or otherwise collision-resistant nonce strategy must be selected with crash consistency and multi-process/device semantics explicitly addressed. A random nonce alone is not accepted without a collision analysis and a defined per-key message-volume bound. The same nonce must never be reused with the same AES-GCM key, including retries, restored backups, concurrent sends or message edits. Retries should retransmit the same ciphertext envelope rather than re-encrypting with a reused nonce. Any content-key rotation resets the nonce namespace only because it creates a new independent key.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence / current status |
|---|---|---|---|
| Google Tink | High-level APIs and misuse-resistant design intent | Exact RFC 9180 suite support, Android API 26–32 coverage, Ed25519/HPKE separation and artifact/license details must be confirmed | Candidate only; exact version, suite support and license evidence not confirmed |
| Bouncy Castle | Broad Java cryptographic provider/API family; potential Android/JVM fit | Provider selection, API behavior, low-level misuse surface, exact HPKE profile and maintenance/version policy need review | Candidate only; exact artifact/version/license/transitives not confirmed |
| Rust `hpke` crate + existing content AEAD provider | Rust-native option for a Rust-owned crypto boundary | Cross-language Android integration, provider compatibility, API 26–32 support and duplicate crypto stack risk | Candidate only; exact crate revision, suite support and license/transitives not confirmed |
| BoringSSL / NSS | Mature lower-level crypto implementations in some platform/network ecosystems | Integration/packaging complexity, API surface and distribution/update obligations; may duplicate platform providers | Candidate only; exact revision, suite API and license/notice evidence not confirmed |
| Do nothing / defer E2EE runtime | Avoids premature crypto dependency | Chat wire contract already specifies ciphertext semantics; no secure chat payload can be produced until implementation exists | Runtime deferred; protocol contract remains unchanged |

## Component and license evidence

| Candidate | Exact version/revision | Required evidence before selection |
|---|---|---|
| Tink | Not selected | Confirm exact HPKE suite (including Base mode), AES-256-GCM content AEAD, Android API 26–32, artifact coordinates, direct/transitive licenses and notices |
| Bouncy Castle | Not selected | Select exact provider/artifact, verify RFC 9180 suite and vectors, API 26–32 behavior, provider conflicts, direct/transitive licenses and notices |
| Rust `hpke` crate | Not selected | Exact crate revision, feature flags, suite mapping, Rust/Android target support, integration boundary and complete license inventory |
| BoringSSL | Not selected | Exact source revision/build, supported APIs, redistribution and notice obligations, and proof that platform stack does not already supply the required functionality |
| NSS | Not selected | Exact source revision/build, HPKE suite coverage, Android integration feasibility, licenses/notices and maintenance path |

All candidate versions and license findings are **not confirmed** in this draft. Root project LICENSE remains absent; Apache-2.0 is project direction only and does not clear candidate libraries or model artifacts.

## Consequences

### Positive

- Maintains the already accepted ciphertext-only contract and standards-based algorithm identifiers.
- Makes key-purpose separation and revocation limits explicit.
- Prevents accidental substitution of AES-GCM for HPKE or signing keys for encryption keys.

### Negative / trade-offs

- Multi-device key wrapping, recovery and rotation add protocol and state-management complexity.
- Android API 26–32 support may constrain library/provider choice.
- Strict nonce lifecycle requires durable, crash-safe design and dedicated tests.

### Security and privacy

Threat model includes malicious LAN/server transport, unauthorized enrolled device, replay/reordering, nonce reuse, key substitution, backup compromise, stale offline device, revoked-device retention, and recovery compromise. Server/Core must see ciphertext only unless the separate one-time per-message Mother-analysis consent in ADR-0020 is granted; that consent path is not an E2EE exception for storage or sync and must remain separately audited. No plaintext in logs, diagnostics, telemetry, crash reports or model context without the specific consent boundary.

### Accessibility and platform behavior

Key setup, device approval, recovery and irrecoverable-loss warnings must be understandable and accessible. API/provider failure must produce a clear fail-closed state, not silent plaintext fallback. Background retries must preserve ciphertext and nonce identity.

### Performance, resource use, and cost

Measure encryption/decryption throughput, HPKE encapsulation/decapsulation latency, key generation and wrapping cost, peak memory, battery and thermal behavior on the Realme 8i reference device and supported Windows host. Workload includes realistic message sizes, multi-device fan-out and rotation bursts. No benchmark values are claimed yet.

## Validation and acceptance criteria

1. RFC 9180 known-answer vectors for the exact selected suite; independent implementation interoperability in both directions.
2. AES-256-GCM known-answer vectors and tamper tests for ciphertext, tag, nonce and AAD.
3. Nonce uniqueness tests across concurrent senders, process restart, retry, crash between persistence and send, backup/restore and content-key rotation.
4. Key-separation tests proving Ed25519 keys cannot be used as HPKE recipients and no key material crosses purpose boundaries.
5. Per-device envelope tests: authorized device decrypts; unapproved/revoked device cannot obtain future content keys; wrong device/key and modified envelope fail.
6. Rotation/revocation tests with online and offline devices, late reconnect, queued messages and backup restore.
7. Recovery tests including partial key loss, full recovery loss, wrong recovery key and restore on a clean device.
8. Android API 26, 27, 28, 29, 30, 31, 32 and 33+ emulator matrix plus physical reference devices, including OEM provider variance.
9. License/provenance audit for exact direct/transitive artifacts and notices; verify any native binaries separately.
10. Resource benchmark with reproducible device model, OS build, message-size distribution, device count, thermal state and battery baseline.

## Migration and exit strategy

The wire contract remains library-neutral. A selected implementation must encode/decode the exact existing suite identifiers and pass cross-implementation vectors. Any suite change requires a versioned contract/ADR, explicit dual-read/rotation strategy, and owner approval. Existing ciphertext is not rewritten without a tested migration plan. Library replacement must preserve key formats or provide a controlled rewrapping migration; private keys are never exported in plaintext.

## Рекомендация (не решение)

**Первый кандидат для proof-of-concept:** Google Tink как high-level API boundary, только если доказана поддержка точного RFC 9180 HPKE Base suite (X25519/HKDF-SHA256 + HKDF-SHA256 + AES-128-GCM), отдельно AES-256-GCM content encryption и Android API 26–32. Это предпочтительнее ручной сборки низкоуровневых примитивов, если фактическая поддержка совпадает с протоколом.

**Резерв:** Bouncy Castle, если Tink не покрывает полный suite или API 26–32. Низкоуровневый API требует строгой обёртки, test vectors и review key/nonce lifecycle. Rust hpke не первый кандидат для Android, пока не доказана интеграционная выгода и не исключено дублирование crypto stack.

Нужны точные suite identifiers, RFC vectors, nonce crash-consistency, API matrix, license/notice inventory и recovery drill. Решение остаётся за владельцем. Версии и лицензии — **не подтверждено**.

## Approval
- **Owner decision:** Pending. No implementation selected.
- **Decision date:** Not assigned.
- **Conditions:** Exact suite interoperability, nonce strategy, API 26–32 proof, recovery/key hierarchy, physical-device benchmarks, and license/notice review. No code or dependency changes are authorized by this draft.

## Owner decision addendum — 2026-12-15 (controlling)

The owner selected **pyhpke (GLF-CAN-098)** for the RFC 9180 HPKE component. The required suite remains HPKE Base mode with X25519, HKDF-SHA256 and AES-128-GCM. This decision supersedes earlier statements in this working draft that no implementation library had been selected.

- Selected: pyhpke (GLF-CAN-098), Python implementation, exact release/revision pending verification.
- Not selected: rfc9180-py and hpke-http. They must not be treated as alternatives for re-selection.
- This selection covers the HPKE component only; it does not change the AES-256-GCM content-encryption contract or the separation of signing, encryption, recovery and TLS keys.
- RFC 9180 test vectors, interoperability, exact API behavior, provenance, direct/transitive licenses, notices and security review remain evidence gates.
- No dependency addition, implementation, code or protocol change is authorized by this ADR.

The selected provider is fixed unless the owner explicitly reopens the decision. The ADR remains Proposed pending evidence; no production-readiness claim is made.
