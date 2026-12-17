# Android Chat E2EE — Tink 1.24.0 reuse decision packet

**Date:** 2026-12-17
**Related:** #591, ADR-0020, ADR-0026, GLF-BLK-032, GLF-CAN-098, Android lockfile baseline #527
**Status:** Strong Android candidate; implementation blocked on canonical AAD/context encoding and cross-language proof. This is not 047 work.

## 1. Exact upstream fit

Google Tink Java 1.24.0 publishes the Android artifact:

- Maven coordinate: com.google.crypto.tink:tink-android:1.24.0
- License: Apache-2.0; exact upstream license is available at the v1.24.0 tag.
- Current Android app: minSdk 26 and Java 17, which are compatible with Tink Java's Android API 24+ and Java 11+ requirements.
- The release provides explicit configuration objects (AeadConfig2026, HybridConfig2026), predefined HPKE parameters, Tink protobuf keyset serialization and direct AndroidKeystore AEAD APIs.

## 2. Exact accepted cryptographic suite compatibility

ADR-0026 requires:
- Content encryption: AES-256-GCM.
- HPKE Base: DHKEM(X25519, HKDF-SHA256), HKDF-SHA256, AES-128-GCM.
- No custom cryptographic primitive or wire-level suite substitution.

Tink 1.24.0 exposes HPKE parameters for X25519/HKDF-SHA256/AES-128-GCM and supports NO_PREFIX output. This is important because the current chat schema separates the 32-byte X25519 encapsulated key from the HPKE ciphertext. A NO_PREFIX HybridEncrypt output is enc || ciphertext; the schema can represent those two components without adding a Tink-specific five-byte prefix.

For content encryption, Tink's AES-256-GCM primitive supports a NO_PREFIX parameter variant. The contract stores nonce and ciphertext separately; the adapter must split the standard 12-byte GCM nonce from the ciphertext+tag output and reassemble it on decrypt. No custom AES or GCM implementation is permitted.

## 3. Safe keyset handling

Use Tink's explicit APIs:
- Public HPKE keyset: TinkProtoKeysetFormat.serializeKeysetWithoutSecret.
- Private HPKE keyset: TinkProtoKeysetFormat.serializeEncryptedKeyset with an AndroidKeystore-backed AEAD.
- Private keyset load: TinkProtoKeysetFormat.parseEncryptedKeyset with the same AndroidKeystore AEAD.
- Content keyset: TINK_PROTOBUF_KEYSET_V1 as required by WrappedContentKeyV2; any plaintext serialization exists only transiently in memory while wrapping to a recipient and is cleared after use.

Do not use AndroidKeysetManager for this task. Its documented opportunistic Android Keystore behavior may disable Keystore and store the keyset in cleartext. Instead, explicitly check the Android Keystore alias, create it only when both key and keyset are absent, and fail closed if the key or encrypted keyset is missing/corrupt. Never overwrite an existing alias silently. AndroidKeystore is not thread-safe and has bounded parallel request capacity; serialize its access.

Use app-private no-backup storage for encrypted keyset blobs. Do not export device private keysets, write plaintext key material to disk, log key bytes, or create fallback plaintext storage.

## 4. Cross-language provider boundary

GLF-BLK-032 records pyhpke (GLF-CAN-098) as the Owner-selected Python HPKE provider. Tink is the proposed Android provider only. They must interoperate on the exact RFC 9180 suite; neither provider is to redefine the wire contract. A cross-language vector must prove:
- Android Tink wraps a Tink-protobuf content-key keyset that the Python provider can unwrap, and vice versa where the provider interface permits.
- KEM, KDF, AEAD, mode, encapsulated-key and ciphertext bytes match the contract.
- Wrong recipient key, modified encapsulated key, modified ciphertext and wrong HPKE info fail closed.

The Python provider selection is not reopened by this packet.

## 5. Unresolved blocker — canonical AAD and HPKE info

ADR-0026 specifies the algorithms and message fields but does not define the canonical byte encoding of:
- message AAD: schema version, conversation ID, message ID, sender Device ID and content-key ID;
- HPKE info: envelope schema version, conversation ID, key ID, recipient Device ID, recipient key ID and key version.

GLF-BLK-032 explicitly notes that this canonical encoding must be resolved before implementation. Do not invent delimiter concatenation, JSON serialization, protobuf messages or a new field order. Tink's APIs can accept caller-supplied byte arrays, but that alone does not prove the required metadata binding. The Owner must accept a canonical encoding (or approve an existing standard encoding) before the message-level encrypt/decrypt adapter can be completed.

## 6. Supply-chain work required before dependency addition

- Add the exact Tink Android 1.24.0 artifact to the version catalog and app dependency only after the AAD implementation boundary is approved.
- Generate the exact dependency candidate from the Android Gradle lockfile workflow; update app/gradle.lockfile, verification-metadata.xml and dependency-metadata.sha256 through the trusted artifact promotion path.
- Update dependency-ledger.csv, sbom-notice-evidence.csv, android-gradle.cdx.json and archive the exact v1.24.0 Apache-2.0 license text. Do not reuse the old Tink 1.7.0 license record as version evidence.
- Verify all direct/transitive licenses, Maven provenance and SHA-256 artifact metadata.
- Run Android APK build, JVM and instrumentation tests on the supported API matrix; no CI workflow or lockfile bypass.

## 7. Decision

**Candidate:** Google Tink Java 1.24.0 for Android only.
**Reason:** Maintained, Apache-2.0, exact RFC 9180 suite support, explicit AndroidKeystore API and Tink keyset serialization match the existing v2 contract shape.
**Not yet integrated:** canonical AAD/HPKE info encoding is not accepted, cross-language interoperability is not yet proven, and the exact dependency graph/notice set has not yet been generated for this release.

This packet records a reusable solution and the proof required to adopt it. It does not add a dependency, change the contract, implement crypto, change key authority or begin 047/042.
