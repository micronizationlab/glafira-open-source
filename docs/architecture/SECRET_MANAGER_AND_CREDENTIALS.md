# Secret Manager and Credentials

**Status:** architecture specification; no secret vault or credential broker is claimed as implemented.
**Owner:** WS06 Identity & Security, with WS05/API adapter integration and WS08 backup/restore controls.

## 1. Purpose and non-negotiable boundary

GLAFIRA must be able to use owner-authorized passwords, API keys, tokens and service credentials without exposing raw values to ordinary application state, logs, task envelopes, browser content or LLM context.

A secret is a protected value. A credential reference is a non-secret identifier that names the secret, service, scope and permitted use. Product code and models should exchange references and authorization decisions, not raw secret strings.

## 2. Secret record

A secret record contains, at minimum:

- opaque secret ID and version;
- service/provider and account/tenant reference;
- credential type and permitted operation scopes;
- encrypted value or platform-protected key reference;
- creation, expiry, rotation and revocation metadata;
- owning user/service/device and allowed execution context;
- provenance and audit policy.

Do not store a secret value in a general profile, chat transcript, task payload, environment dump, URL, command-line argument or ordinary configuration file.

## 3. Storage and key protection

Secret values must be encrypted at rest. Encryption keys must be protected by platform-backed facilities and must not be hard-coded or stored beside ciphertext.

- **Android:** use Android Keystore-backed keys and the strongest supported protection for the device/API level. Device-private keys are non-exportable where the platform supports it.
- **Windows:** use an OS-backed user/machine protection facility such as DPAPI/Credential Manager/CNG, selected and tested for the exact packaging and service identity.
- **Server:** use a host-backed key store or separately approved key-management service. The hosting OS, supervisor identity and key lifecycle are deployment decisions and remain open until explicitly selected.
- **Portable/shared storage:** contains only encrypted records and non-secret metadata. It never contains plaintext keys or a copy of a device's non-exportable private key.

The exact backend implementation is platform-specific and is not selected by this specification. No OS permission, secure hardware or key-store capability may be claimed unless verified on the target device.

## 4. Scoped retrieval and use

1. A caller requests a named credential reference for a declared service and operation.
2. The identity and owner-policy layers verify subject, target, scope, autonomy, expiry and required confirmation.
3. The Secret Manager returns a short-lived handle or injects the value directly into the approved adapter's protected execution context.
4. The adapter performs only the declared operation.
5. The handle expires/revokes and the access event is audited without recording the secret.

Raw secret values are never returned to the LLM, UI component state, general task envelope, tool description, page DOM, screenshot annotation or log. If a connector requires a header/body value, the adapter receives it just-in-time and redacts it from request/response diagnostics.

## 5. Rotation, revocation and lifecycle

Support explicit create, validate, rotate, revoke, expire and delete operations. Rotation creates a new version; consumers switch only after validation. Revocation blocks new retrieval immediately and invalidates cached handles as soon as the platform/runtime permits. Failed refresh must not silently fall back to an expired or revoked credential.

Credential lifecycle events record the secret ID/version, actor, service, scope, result and time. They never record the value, full token, password, private key or recoverable hash of a low-entropy secret.

## 6. Backup and recovery

Secret backup is a separate security decision from ordinary data backup.

- Never back up plaintext secrets or exportable copies of device-bound private keys.
- Portable backup may contain encrypted secret records only when a separately approved key-recovery design protects the encryption key independently.
- Device-bound keys that cannot be restored must be re-created through device enrollment/re-authentication after restore.
- A restore is not successful merely because ciphertext files exist; verify key availability, access policy and credential validation without logging the secret.
- Do not introduce cloud KMS, paid vaults or cross-device secret replication without an owner-approved deployment decision.

## 7. Threat and logging controls

Threats include process memory inspection, crash dumps, clipboard leakage, browser DOM exposure, accidental prompt inclusion, debug logs, telemetry, backups and unauthorized adapter reuse. Mitigations include least privilege, short-lived handles, redaction at source, no secret-bearing exception messages, scoped adapter APIs and auditable revocation.

Secret values must be redacted before log formatting, not after a log record has been persisted. Tests use synthetic credentials only.

## 8. Related specifications

- [Owner Policy and Micro-Intelligence](OWNER_POLICY_AND_MICROINTELLIGENCE.md)
- [Device and Browser Automation](DEVICE_AND_BROWSER_AUTOMATION.md)
- [API Integration Gateway](API_INTEGRATION_GATEWAY.md)
- [Cross-Product Contracts](CROSS_PRODUCT_CONTRACTS.md)
- [Backup/Restore Verification](BACKUP_RESTORE_VERIFICATION.md)

**Implementation status:** specified only. Platform key-store adapters, encrypted vault storage, rotation, revocation, secret backup and recovery are not claimed as implemented.
