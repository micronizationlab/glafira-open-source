# ADR draft — GLF-BLK-020 TLS and pairing-time pinning
# ADR draft — GLF-BLK-020 TLS and pairing-time pinning

- **Status:** Proposed — research and owner decision pending
- **Date:** 2026-12-15
- **Decision owner:** Repository owner (decision not yet requested)
- **Related:** ADR-0013, ADR-0020, ADR-0026; `docs/governance/UPSTREAM_LICENSE_COMPATIBILITY_AUDIT_2026-12-15.md`

> This is an unnumbered working draft. It is not an accepted ADR, implementation authorization, dependency selection, or production-readiness statement.

## Context and requirements

## Scope boundary with GLF-BLK-032

This ADR governs **transport-channel TLS, peer authentication, pairing-time pinning, and certificate/key rotation for the channel**. It does not define message payload encryption, conversation content keys, HPKE envelopes, or E2EE key recovery. Those are exclusively covered by the separate GLF-BLK-032 draft. TLS protects the connection; it is not a substitute for end-to-end message encryption.


ADR-0013 requires authenticated encrypted transport and pairing-time pinning. QR pairing carries a short-lived challenge and a server certificate/public-key fingerprint; LAN presence is not trust. The selected transport must preserve explicit owner approval, fail-closed authentication, revocable sessions, and migration from the current Stage 1 boundary without creating a second independent TLS stack.

Requirements:

- Authenticate the intended peer before issuing or accepting a device session.
- Bind first trust to the owner-approved pairing ceremony; do not trust DNS, LAN discovery, IP address, or a QR endpoint alone.
- Select the pin representation explicitly: certificate fingerprint or SPKI/public-key pin. The QR payload and verification code must use the same canonical representation.
- Support planned rotation with a bounded overlap period, expiry handling, and owner-controlled recovery from legitimate key loss.
- Enforce a documented TLS minimum and reject protocol/cipher downgrade.
- Define Windows and Android API/platform support, including proxy and private-CA behavior.
- Keep private keys, bearer tokens, pin material that is secret, and recovery codes out of logs and model context.
- Do not introduce a second TLS implementation unless an evidenced platform or interoperability requirement cannot be met by the existing platform stack.

## Decision

**No implementation or library is selected in this draft.** The preferred evaluation order is to reuse platform TLS where it satisfies the complete requirements: Windows Schannel for Windows-native clients and Android platform TLS/Conscrypt through the existing networking boundary. Evaluate rustls only for a Rust-owned transport boundary where platform TLS cannot satisfy a documented requirement. OpenSSL/BoringSSL remain contingency candidates, not defaults.

Before an owner decision, the ADR must establish whether the existing Bridge transport can use one platform TLS abstraction with consistent pin verification and error semantics. A second TLS stack is justified only by a reproducible compatibility/security gap and a documented maintenance cost comparison.

### Trust bootstrap and pin semantics

1. Desktop/Core generates or presents a pairing challenge with a short expiry and one-time nonce.
2. Android scans the challenge, validates its structure/expiry, and displays the peer identity plus a short authentication fingerprint for user confirmation.
3. Both peers prove possession over the authenticated channel; the channel identity must match the owner-approved pairing fingerprint.
4. Persist only the minimum pin state needed for subsequent verification, protected by platform storage. Never treat a previously observed network endpoint as trust.
5. Re-pairing or pin replacement requires an explicit owner-authorized recovery flow; a transport error or expired certificate must never silently clear a pin.

The final choice between certificate and SPKI pin remains **unresolved**. SPKI may permit certificate renewal with the same key, while certificate pinning binds the full certificate. Rotation and recovery consequences must be demonstrated before selecting either.

### Rotation, expiry and recovery

- Support current and next pin during an explicitly bounded overlap; never accept arbitrary chains during rotation.
- A pin change must be authenticated by the old trusted identity or a separately defined owner-authorized recovery ceremony.
- Expired certificates fail closed. Renewal must not reset identity trust.
- If the old private key is lost, use a recovery path that proves owner authority out-of-band and records revocation of the old device/server identity. Do not offer a silent “accept new certificate” bypass.
- Recovery must be rate-limited, auditable, and resistant to replay and downgrade.

### TLS floor and downgrade policy

The final TLS minimum and cipher policy are pending current platform/upstream compatibility evidence. The implementation must negotiate only the selected minimum or newer, reject fallback to plaintext or obsolete protocol versions, and produce a diagnosable error without exposing secret material. No custom cipher suite is proposed.

## Alternatives considered

| Alternative | Advantages | Disadvantages / risks | Evidence / current status |
|---|---|---|---|
| Windows Schannel + Android platform TLS/Conscrypt | Reuses maintained OS/provider stacks; avoids a second TLS implementation | Different provider behavior, trust stores, pin APIs and platform-version behavior require parity tests | Candidate; exact API/provider versions and complete compatibility matrix not confirmed |
| Rustls | Rust-owned transport behavior and explicit dependency boundary | May duplicate platform TLS already used by clients; adds version, packaging and provider maintenance | Candidate; exact revision, license inventory and need not yet confirmed |
| OpenSSL | Broad interoperability and mature ecosystem | Separate crypto/TLS stack, packaging and update surface; may duplicate platform capability | Contingency only; exact version, build configuration and license evidence not confirmed |
| BoringSSL | Used by some platform/network stacks; can be suitable where already supplied | Not a general-purpose drop-in distribution choice; update and redistribution boundary needs exact review | Contingency only; exact revision, integration route and license/notice requirements not confirmed |
| Do nothing / defer pinning | No immediate integration cost | Violates ADR-0013's authenticated pairing trust requirement for networked use | Rejected for networked pairing; temporary local-only tests must remain isolated |

## Component and license evidence

| Candidate | Exact version/revision | License / notices | Platform evidence |
|---|---|---|---|
| Windows Schannel | OS API; exact supported Windows builds not yet recorded | Windows platform terms; not treated as an OSS package | Windows target; exact minimum OS and pin API behavior to verify |
| Android platform TLS / Conscrypt | Provider and Android API versions not selected | Exact provider artifact/license and transitive notices not confirmed | Android minSdk 26; verify each supported API level and OEM/provider behavior |
| rustls | Not selected | Exact revision and direct/transitive license inventory not confirmed in this draft | Rust targets; verify Windows integration and Android relevance before considering |
| OpenSSL | Not selected | Exact version/build/license and notice obligations not confirmed | Potential Windows/Android; no need established |
| BoringSSL | Not selected | Exact revision and redistribution/notice obligations not confirmed | Potential platform integration; no standalone adoption assumed |

No candidate is cleared for dependency adoption. Root project LICENSE remains absent; Apache-2.0 is project direction, not a published grant. This risk remains open.

## Consequences

### Positive

- Consistent device trust model across pairing and later sessions.
- Explicit pin rotation and recovery rather than ad hoc certificate acceptance.
- Avoids unnecessary duplication of cryptographic transport stacks.

### Negative / trade-offs

- Platform TLS providers may differ in certificate-chain, proxy, and pinning behavior.
- Recovery must be designed carefully to avoid turning support workflows into trust bypasses.
- Exact API-level support and error behavior increase test-matrix size.

### Security and privacy

Threats include LAN MITM, DNS/IP spoofing, QR replay, stale pin reuse, certificate expiry, malicious proxy interception, downgrade, compromised old key, and recovery social engineering. Tests must prove that each fails closed. Pinning is not a substitute for normal certificate validation or secure key custody. No private key export or custom cryptography.

### Accessibility and platform behavior

Pairing must show clear peer identity and fingerprint confirmation, expose accessible error states, and provide a non-camera/manual comparison path where practical. Do not present a confusing raw certificate dump as the only recovery UI.

### Performance, resource use, and cost

TLS handshake latency, CPU, memory and battery must be measured on Windows host and reference Android device. Reuse of OS TLS is expected to reduce packaging burden, but this is a hypothesis until measured. No numeric resource claim is accepted yet.

## Validation and acceptance criteria

Reproducible evidence must include:

1. A compatibility matrix for supported Windows builds and Android API 26 through current target, including provider identity/version.
2. Positive handshake and pin-match tests for each supported platform.
3. Negative tests: wrong pin, changed certificate with same/different key, expired certificate, untrusted CA, hostname mismatch, replayed/expired QR nonce, MITM proxy, TLS downgrade, plaintext endpoint, unsupported protocol, revoked identity, and interrupted rotation.
4. Rotation test: old+new overlap, client upgrade at different times, expiry of overlap, and recovery after old-key loss.
5. Proxy/private-CA behavior documented without weakening pin verification.
6. No-secret logging test and packet-level confirmation that credentials are not sent before peer authentication.
7. Benchmark method and hardware: handshake latency, CPU, peak memory, and Android battery impact across cold/warm connections.
8. A proof that only one TLS stack is packaged unless the ADR records the measured reason for a second.

## Migration and exit strategy

Keep Bridge transport behind a narrow interface so pin representation and TLS provider can change without changing domain authorization or operation contracts. If migrating from an existing certificate pin, define a versioned dual-read/controlled-rotation period; do not clear pins wholesale. A provider replacement requires interoperability tests, a documented rollback window, and owner approval.

## Рекомендация (не решение)

**Предлагаемый кандидат:** Windows Schannel для Windows и Android platform TLS/Conscrypt через общий узкий transport/pinning interface.

**Почему:** reuse-first, поддерживаемые платформенные TLS-провайдеры и отсутствие отдельного TLS stack без доказанной необходимости. Это лучше соответствует архитектуре, чем преждевременное включение rustls/OpenSSL/BoringSSL параллельно с OS TLS.

**Условия до выбора:** подтвердить одинаковую fail-closed pin semantics на Windows и Android API 26+, certificate/SPKI rotation, proxy/private-CA поведение, TLS floor и parity negative tests. Если платформенные провайдеры не обеспечат совместимость, rustls можно рассмотреть с доказательством необходимости.

Окончательный выбор, pin representation и TLS floor оставлены владельцу. Версии и лицензии конкретных provider artifacts — **не подтверждено**.


## Candidate register cross-reference

The following register links are evaluation inputs only; all remain **CANDIDATE** and none is selected by this draft:

- **GLF-CAN-097 — OkHttp CertificatePinner:** direct Android pinning candidate. Verify exact artifact/version and license, pin backup/rotation behavior, hostname/chain validation interaction and minSdk 26 support.
- **GLF-CAN-033–040 — sync/network alternatives:** adjacent transport/topology candidates only. They are not TLS/pinning implementations and do not replace Bridge authorization, durable operation semantics or pairing trust.
- **GLF-CAN-071 — Caddy:** server HTTPS termination candidate only; it does not solve client-side pairing-time pin verification or pin lifecycle.

No candidate status changes, dependency selection or implementation authorization follows from these links.

## Approval
- **Owner decision:** Pending. No candidate selected.
- **Decision date:** Not assigned.
- **Conditions:** Complete platform/provider evidence, pin/rotation/recovery threat review, license/notice verification, negative tests, and resource measurements. No code or dependency changes are authorized by this draft.
