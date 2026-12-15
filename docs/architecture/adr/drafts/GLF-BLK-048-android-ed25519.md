# ADR draft — GLF-BLK-048 Android Ed25519 API compatibility

- **Status:** Proposed — research and owner decision pending
- **Date:** 2026-12-15
- **Decision owner:** Repository owner (decision not yet requested)
- **Related:** ADR-0013, ADR-0016, ADR-0020; RFC 8032; `docs/governance/UPSTREAM_LICENSE_COMPATIBILITY_AUDIT_2026-12-15.md`

> This is an unnumbered working draft. It does not change minSdk, select a provider, authorize a dependency, or claim hardware-backed Ed25519 support on API levels where that has not been demonstrated.

## Context and requirements

The project currently targets Android minSdk 26. ADR-0013 requires a per-installation Ed25519 signing key for device identity and proof of possession. The upstream compatibility audit records that the current Android Keystore Ed25519 path requires API 33+ and the implementation rejects SDK levels below 33. This leaves API 26–32 as an unresolved compatibility gap.

The gap must be closed without raising minSdk and without replacing Ed25519 with another signature algorithm. Private signing keys must never be exported or persisted in plaintext. A fallback must not be described as hardware-backed unless device/API evidence proves that property.

Requirements:

- Generate and use Ed25519 keys on Android API 26–32 while preserving minSdk 26 and the Ed25519 identity contract.
- Prefer platform-protected key custody; if a provider requires software-held private key bytes, encrypt/wrap them with a separately protected key and document the residual risk.
- Separate signing identity from HPKE/encryption keys under ADR-0020.
- Document what is and is not hardware-backed, StrongBox-backed, TEE-backed, or software-only for each API/provider/device class.
- Define key migration, re-enrollment, backup and recovery without plaintext private-key export.
- Validate emulator and physical-device behavior across API 26–32, including OEM/provider variance.
- Record exact artifact versions, direct/transitive licenses and notices before adoption.

## Decision

**No provider is selected in this draft.** The design must preserve Ed25519 and minSdk 26. Evaluate Android Keystore on API 33+ as the preferred native path, and evaluate Conscrypt, Bouncy Castle and Tink for API 26–32 only after proving the exact Ed25519 key-generation/signing capability and secure key-custody design.

The key question is not merely whether a provider can compute Ed25519 signatures. It must also support safe private-key creation/import, persistence, process-restart use, rotation and recovery under Android's actual API and provider constraints.

### Proposed compatibility boundary

- API 33+: evaluate native Android Keystore Ed25519 generation/use. Hardware backing must be queried/attested where available and reported as a capability, not assumed.
- API 26–32: evaluate a maintained provider capable of Ed25519 with a protected key-wrapping design. If the provider creates a software private key, the raw key must exist only transiently in memory during generation/signing and be stored only as authenticated ciphertext under a Keystore-protected wrapping key, if that wrapping primitive is available on the API/device.
- If an API 26–32 device cannot provide an acceptable protected wrapping key, do not silently store plaintext or claim equivalent hardware protection. Fail device enrollment closed with a clear explanation or use a separately owner-approved recovery/re-enrollment policy; do not raise minSdk as a shortcut.
- Persist public key, key identifier, algorithm, provider metadata and creation/rotation state. Never persist raw private-key bytes in Room, preferences, files, logs, backups or exported diagnostics.
- Ed25519 keys remain signing-only. Chat E2EE encryption keys are separate and evaluated under GLF-BLK-032.

### Hardware-backed guarantee levels

The implementation and UI must distinguish:
1. **Hardware-backed attested:** key is generated and used in hardware-backed Keystore/TEE/StrongBox with verifiable attestation and documented device support.
2. **Keystore-protected software key:** private key material is wrapped by a Keystore-protected key but signature operations occur in software; this is not equivalent to hardware-backed Ed25519.
3. **Software-only fallback:** private key material is not hardware-backed; this is not accepted as the default without explicit owner decision and a threat-model exception.

No blanket claim may be made for all Android API 26+ devices. A physical-device matrix must verify actual behavior.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence / current status |
|---|---|---|---|
| Android Keystore Ed25519 API 33+ | Native key lifecycle and platform protection where supported | Does not close API 26–32 gap; hardware backing varies by device | Candidate for API 33+; exact API/provider and hardware-attestation matrix to verify |
| Conscrypt | Android/JVM crypto provider option; may fill provider gaps | Exact Ed25519 generation/signing, Android API coverage, Keystore key interoperability and artifact compatibility need proof | Candidate only; exact version, capability and license evidence not confirmed |
| Bouncy Castle | Java Ed25519 implementation candidate with broad provider ecosystem | Software private-key handling may be required; provider conflicts, performance and key-custody design need proof | Candidate only; exact artifact/version/license and Android behavior not confirmed |
| Google Tink | High-level crypto API and keyset abstractions | Exact Ed25519 signing primitive support and ability to meet existing identity format must be verified; may not directly solve Keystore-backed Ed25519 | Candidate only; exact version/capability/license not confirmed |
| Do nothing / retain API 33 gate | No new crypto provider or storage code | API 26–32 devices cannot enroll; conflicts with current minSdk compatibility expectation | Not acceptable as final resolution; temporary explicit limitation only |

## Component and license evidence

| Candidate | Exact version/revision | License / notices | Required proof |
|---|---|---|---|
| Android Keystore | Platform API; exact OS/API build not selected | Android platform terms; not an OSS package license | Ed25519 availability, key generation/use, attestation and hardware level on API 33+ devices |
| Conscrypt | Not selected | Exact artifact, direct/transitive license and notices not confirmed | Ed25519 sign/verify, provider order, API 26–32 and Keystore wrapping integration |
| Bouncy Castle | Not selected | Exact artifact, direct/transitive license and notices not confirmed | Ed25519 key persistence strategy, provider compatibility, API 26–32 behavior and secure erase limitations |
| Tink | Not selected | Exact artifact, direct/transitive license and notices not confirmed | Exact Ed25519 primitive and compatibility with existing public-key/signature encoding; Keystore integration |

No provider version or license is asserted as confirmed. Root project LICENSE remains absent; Apache-2.0 is project direction only and does not clear a provider or its transitive artifacts.

## Consequences

### Positive

- Preserves existing Ed25519 identity and minSdk 26 requirements.
- Makes hardware guarantees explicit rather than implying all Keystore keys are hardware-backed.
- Prevents signing keys from being reused for chat encryption.

### Negative / trade-offs

- API 26–32 may require encrypted software-key storage, with weaker guarantees than hardware-native signing.
- Provider and OEM differences increase test and support burden.
- A secure wrapping design introduces recovery and key-loss complexity.

### Security and privacy

Threats include app-data extraction, rooted devices, backup leakage, malicious provider substitution, key export, memory disclosure, downgrade to weaker storage, OEM/provider bugs and device loss. Keystore wrapping protects at-rest bytes but does not guarantee protection against a compromised running process or rooted OS. Attestation must be validated, not inferred from API level. Recovery must never transmit private key bytes in plaintext. Device revocation remains owner-authoritative under ADR-0013.

### Accessibility and platform behavior

Enrollment failure must explain whether the device is unsupported, hardware protection is unavailable, or a provider operation failed. Do not expose a misleading “secure hardware” badge. Provide an owner-controlled re-enrollment route consistent with device revocation semantics.

### Performance, resource use, and cost

Measure key generation, signing/verification latency, encrypted-key load/store cost, startup impact, battery and thermal behavior on API 26–32 physical devices and API 33+ controls. No numeric performance or hardware-backed coverage claim is made yet.

## Validation and acceptance criteria

1. API 26, 27, 28, 29, 30, 31, 32 and 33+ test matrix, with Android version, build fingerprint, OEM/model and provider/version recorded.
2. Generate Ed25519 key, persist/reload, sign, verify and rotate after process death and device reboot.
3. Prove raw private-key bytes never appear in Room, preferences, ordinary files, backup payloads, logs, crash reports or exported diagnostics.
4. For wrapped software keys, verify AEAD integrity, wrapping-key custody, key invalidation behavior, backup exclusion and failure handling after Keystore reset.
5. Record hardware security level and attestation evidence where available; distinguish TEE/StrongBox/software accurately.
6. Negative tests for corrupted wrapped key, missing wrapping key, provider removal/update, API downgrade, invalid signature, stale/revoked device and restore to a different device.
7. Migration test from current API 33+ Keystore key records and any existing API 26–32 rejected/enrollment-failure state; no identity silently changes.
8. Recovery test: owner-authorized revocation and new enrollment without exporting the old private key.
9. License/provenance check for exact provider and all transitive/native artifacts.
10. Physical tests on at least one representative API 26–32 device and API 33+ device; emulator results alone are insufficient.

## Migration and exit strategy

Keep the device-signing interface independent of the provider. Store algorithm and provider metadata with the public-key identity record, but never expose provider-specific private-key objects in contracts. Provider replacement must support controlled re-enrollment or secure key migration only where export policy permits; otherwise revoke and enroll a new key under owner authorization. No silent identity substitution. Roll back by disabling new enrollment on the affected provider while preserving existing valid public-key verification until owner-directed re-enrollment.

## Рекомендация (не решение)

**Предлагаемая схема-кандидат:** API 33+ — native Android Keystore Ed25519, если тесты подтверждают генерацию/подпись и фактический уровень защиты. API 26–32 — проверить Conscrypt/provider interop; если полного native custody нет, оценить Bouncy Castle с private key, хранимым только как authenticated ciphertext под отдельным Keystore-protected wrapping key.

**Почему:** сохраняются minSdk 26 и Ed25519 identity contract; native путь используется там, где платформа его предоставляет. Для старых API не делается ложное обещание hardware-backed: wrapping software key защищает данные at rest, но не эквивалентен hardware signing и не защищает от компрометации работающего процесса.

Нужны физические устройства API 26–32, proof Keystore wrapping availability, export/backup tests, attestation evidence и provider/license inventory. Если защищённое wrapping недоступно, enrollment fail closed либо отдельное owner-approved исключение. Окончательный выбор за владельцем; версии/лицензии — **не подтверждено**.


## Candidate register cross-reference

The following entries remain **CANDIDATE** and are linked for evaluation only:

- **GLF-CAN-032 — libsodium:** cryptographic primitive candidate. Verify Android API 26–32 availability, Ed25519 key generation/signing and whether the private-key lifecycle can meet the accepted custody boundary.
- **GLF-CAN-073 — Google Tink:** cryptographic API candidate. Its exact Ed25519 signing support and wire-format compatibility must be demonstrated; envelope-encryption capability alone does not satisfy device-signing identity.
- **GLF-CAN-081 — native platform credential vault APIs:** relevant to Android Keystore/key-wrapping and platform custody. It does not itself prove Ed25519 signing availability below API 33.
- **GLF-CAN-099 — Bouncy Castle:** intentionally not allocated as a separate candidate ID because it is already discussed as an alternative in this draft. It remains an unselected alternative, not a REGISTERED block.

- **GLF-CAN-126 — hpke-http:** not applicable to device-signing identity; HTTP-layer HPKE middleware does not supply Ed25519 key generation, signing or private-key custody. It remains linked only to the separate GLF-BLK-032 integration assessment.

Conscrypt is discussed as a research alternative in this draft but has no separate candidate ID in the current registry; do not invent one or imply registry status. All candidate links are traceability only and do not authorize dependency changes.

## Approval
- **Owner decision:** Pending. No provider selected.
- **Decision date:** Not assigned.
- **Conditions:** API 26–32 physical-device proof, secure fallback key custody, honest hardware-backed capability reporting, migration/recovery validation, and exact license/provenance review. No code or dependency changes are authorized by this draft.
