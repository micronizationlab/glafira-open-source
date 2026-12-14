# ADR-0029 — Android Tink chat key custody and HPKE v2

- **Status:** Accepted as a subordinate implementation decision under ADR-0020
- **Date:** 2026-12-14
- **Scope:** Android Stage 1 chat cryptography only

## Decision

Use Google Tink Android 1.24.0 for all chat HPKE and AEAD primitives. Do not implement cryptographic primitives locally and do not add a second crypto provider.

The device HPKE suite is exactly RFC 9180 BASE mode with DHKEM(X25519, HKDF-SHA256), HKDF-SHA256 and AES-128-GCM, using Tink `NO_PREFIX`. Tink's combined HPKE output is split into the 32-byte X25519 encapsulated key and the remaining ciphertext to match the v2 envelope contract. The recipient keyset must be a single public HPKE keyset with those exact parameters.

Each conversation content key is a Tink AES-256-GCM keyset. Message associated data is a versioned, length-prefixed binary encoding of conversation ID, message ID, sender device ID, schema version and algorithm identifier. The HPKE context similarly binds the conversation, content-key ID, recipient device ID, recipient device-key ID/version and exact algorithm suite.

## Local key custody

- Device HPKE private keysets and per-conversation content keysets are serialized only through Tink `TinkProtoKeysetFormat.serializeEncryptedKeyset`.
- The keyset-encryption AEAD is Tink's Android Keystore integration, backed by one non-exportable, device-scoped AES-256-GCM master alias.
- The master alias is namespaced by a SHA-256 digest of the device ID. Keyset AAD binds purpose, device ID, conversation ID, key ID and key version.
- Encrypted keyset files are stored only below Android `noBackupFilesDir`; they are excluded from platform backup/restore because the Keystore master key is device-bound.
- HPKE private keyset files are versioned. Rotation creates a new version and preserves old versions for historical-message decryption until explicit owner-authorized retention cleanup.
- Conversation content keysets are stored under opaque hashes of conversation and content-key IDs; old key IDs remain separate files.

## Fail-closed behavior

The implementation does not use `AndroidKeysetManager` and has no cleartext fallback. If encrypted keyset artifacts exist but the master Keystore alias is missing, invalidated or unusable, loading and new-key creation fail closed. Existing files are preserved. A missing historical HPKE key version is never silently regenerated. Recovery follows the already accepted owner re-enrollment/recovery process; this ADR does not change that policy.

Atomic file writes protect encrypted keyset updates. The implementation never writes plaintext keysets, private keys or message plaintext to disk, logs, analytics, prompts, Core or Bridge caches. Temporary serialized keyset byte arrays are cleared after wrapping/unwrapping where the JVM permits.

## Boundaries

No changes to owner/device identity, key ownership, recovery authority, Core persistence, server-side authorization, chat permission scopes, PrivateNotesStore, OutboxStore or task/project storage. Core receives only the public Tink HPKE keyset and opaque wrapped content-key envelope. No new cryptographic algorithm, custom KDF, custom AEAD, cloud key service or external egress is introduced.
