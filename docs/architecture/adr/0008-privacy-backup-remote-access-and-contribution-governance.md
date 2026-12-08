# ADR-0008 — Privacy Retention, Backup Operations, Remote Access and Contribution Governance

> **Stage 1 topology supersession:** ADR-0010–ADR-0016 supersede the conflicting server-hosted Mother/PostgreSQL Stage 1 topology in sections 47, 47.1 and 48 below. Stage 1 uses Windows Core Lite + SQLite as the sole shared-data authority; full Mother Core/PostgreSQL is Stage 2. Decisions 44–45 (local destinations and retention), privacy, consent, key lifecycle, recovery targets and compatible operational safeguards remain in force. See the current [Backup and Restore Verification Plan](../BACKUP_RESTORE_VERIFICATION.md).

- **Status:** Accepted by project owner
- **Date:** 2026-12-04
- **Decision owner:** Repository owner
- **Scope:** GLAFIRA Open Source
- **Supersedes/refines:** ADR-0007 decisions 40, 20–22 and 39 where operational details are made more specific; related privacy, backup, Mother Desktop, contribution and asset-provenance policies.

## Purpose and implementation boundary

This ADR records owner answers 41–52, reconciled with expert recommendations. It refines policy and operational requirements; it does not claim the described controls are already implemented. The Implementation Register remains authoritative for executable status.

## I. Diagnostics, conversations and tool traces

### 41. Diagnostic log retention and redaction

Use configurable retention classes with these MVP defaults:

- diagnostic logs: 30 days;
- debug/trace logs: 7 days;
- crash reports: 14–30 days;
- security/audit metadata: longer retention under a separately documented policy, without sensitive payload content.

Secret and personal-data filtering must be enforced inside the logging pipeline, not left to developer discipline. Redaction tests must prove that passwords, API/session tokens, VPN keys, private keys, sensitive PII and personal message content do not enter ordinary logs. Logs remain local and encrypted at rest. Export requires an explicit owner action; remote transfer is opt-in only.

Security/audit retention duration must be set per event class after threat, privacy and legal review; do not assume indefinite retention for all audit events.

### 42. Conversation history and archive

MVP conversation history is retained until the owner explicitly deletes it. Provide a manual archive tool for selected conversations or date ranges:

- export to an encrypted archive with manifest, checksums and metadata;
- verify archive integrity before removing source records;
- allow the owner to restore or read the archive;
- do not automatically inject archived conversations into model context;
- remove archived source records from active SQLite/PostgreSQL only after successful export and explicit owner confirmation.

Automatic TTL deletion is deferred and, if later introduced, must be explicitly configured by the owner.

### 43. Tool and agent execution logs

Record metadata by default: tool name/version, trace/task/device identifiers, actor and agent role, input/output hashes, policy decision, allow/deny outcome, usage, latency, error code, model version and timestamp. Do not store full tool arguments or results by default.

Full-content capture is permitted only in a temporary, explicitly enabled debug session with visible UI indication, redaction and automatic expiry. The debug session must automatically turn off after its configured TTL (MVP range: 1–4 hours), record enable/disable events and never activate silently. No full capture without owner consent.

## II. Backup operations

### 44. Local backup destinations

Create backups by default in an application-managed, protected user-data directory and expose its path clearly. Allow one or more owner-selected additional destinations such as another volume, external disk or NAS.

Before writing, validate destination availability, permissions, free space and integrity. If an additional destination is unavailable, continue the primary local backup when possible and explicitly notify the owner that the additional copy was not created. Never silently skip a requested destination. Encryption keys must not be stored in plaintext beside backup data.

### 45. MVP retention and storage governor

Retain 14 automatic daily snapshots. Also retain 3–5 manual snapshots as an initial bounded allowance; manual snapshots are not silently deleted by ordinary automatic rotation.

Implement a storage governor with an overall storage limit, free-space monitoring and transparent cleanup policy:
1. warn the owner when storage usage/free-space thresholds approach the configured limit (initial warning range: 85–90% used);
2. rotate the oldest automatic snapshots first;
3. consider removing older manual snapshots only when necessary, after explicit warning/confirmation;
4. never delete the only verified recovery point;
5. report every cleanup and any backup that could not be completed.

Run periodic test restores. Snapshot count or file existence alone is not proof of recoverability.

## III. Server networking and deployment

### 46. Remote access

Enable network exposure in stages: local-only, trusted LAN, then remote access only by explicit owner opt-in. Server is not publicly reachable by default.

Before enabling remote access, validate TLS/certificate configuration, strong authentication, enrolled device identity, authorization, rate limiting, replay protection and audit logging. Recommend a private tunnel such as Tailscale or WireGuard; IP allowlisting or mutual TLS may be used as additional controls. Disable dangerous administrative endpoints from public ingress.

Show a clear warning and checklist before activation, including: “You are exposing the server to the internet. Verify TLS and strong authentication before continuing.” Any port forwarding, reverse proxy or tunnel setup must be visible, logged and confirmed by the owner.

### 47. Historical server deployment path — superseded for Stage 1 by ADR-0010–ADR-0016

**HISTORICAL / NON-NORMATIVE for Stage 1.** The later owner-accepted ADR-0010–ADR-0016 select Windows Server Desktop + separate Python Core Lite + SQLite for Stage 1, with Android as authenticated client. Full Mother Core/PostgreSQL and server model runtime are Stage 2.

The owner's own Windows computer is the Stage 1 host for Core Lite; a separate rented server is not required. PostgreSQL, Ollama and full Mother Core are deferred to Stage 2. Exact Stage 2 OS, CPU/GPU/RAM/storage and process supervisor remain subject to inventory and reproducible validation.

Remote access remains disabled by default and follows the staged local-only → trusted-LAN → explicit remote opt-in policy above. A reachable internet connection does not imply that the owner-operated server is reachable.

## IV. Mother Core runtime and owner security

### 47.1. Owner-approved recovery objectives (targets retained; inventory split by stage)

Initial recovery targets are **RPO ≤24 hours** and **RTO ≤8 hours**. These are targets to be verified by clean-environment restore drills, not demonstrated guarantees. **Stage 1:** back up the authoritative Core Lite SQLite database, task/operation journal, durable receipts, tombstones, shared source records and versioned configuration. Android's device-local credential vault remains on the device; any vault export is separate, owner-initiated, encrypted and separately recoverable. Stage 1 has no required model weights or PostgreSQL database. **Stage 2:** extend backup coverage to PostgreSQL authoritative records, Mother operation/audit journals, memory source records, versioned configuration and model manifests. Vector indexes are derived and rebuilt from source records. Model weights may be re-downloaded from allowlisted sources and verified by immutable digest rather than copied into every backup.

### 48. Historical server-side Mother runtime proposal — superseded for Stage 1 by ADR-0010–ADR-0016

**HISTORICAL / NON-NORMATIVE where it describes a separate server-hosted Mother in Stage 1.** Python 3.12/FastAPI remains the accepted runtime for the separate Windows Core Lite process in Stage 1 and the full Mother Core in Stage 2. Server Desktop supervises Core Lite on the same Windows host; Core Lite is not a second business Core embedded in the Tauri renderer. Before deployment, pin one exact Python 3.12 patch release in the server runtime manifest and use that exact interpreter version across build, test and production environments; do not float patch releases. Changing the exact interpreter pin requires a compatibility study and an owner-approved ADR.

Pin server runtime dependencies and lock them with hashes. Produce an SBOM for distributable runtime packages and deployment images. The server process supervisor, service lifecycle, operating-system integration, health checks, restart/watchdog behavior, graceful shutdown and log destinations must be specified in the server deployment design; this ADR does not select a particular supervisor or hosting OS.

Every server runtime update must be signed by the project's release-signing key, whose private component is kept separately from the distribution channel. The server must verify the artifact signature against a trusted public key provisioned through a separate trust path before installation; a checksum or authenticated download from the same update endpoint is not sufficient. Invalid, missing or unverifiable signatures block installation. Updates must not silently change dependency versions and must support a documented recovery/rollback path. Keep accelerator drivers, model weights and model-serving resources separately managed rather than embedding them in one opaque client installer. The three server model identities and their deployment profiles remain governed by the owner-approved model selection record.

### 49. Session lock and step-up authentication

Default idle lock is 15 minutes, configurable from 1 to 60 minutes. Provide stricter policy for shared/public devices. Critical operations require step-up authentication regardless of idle timeout or current session activity, including data deletion/export, key rotation, device revocation, entitlement or token changes, remote-access activation and security-policy changes. Biometrics may provide convenience unlock; PIN/password and recovery material remain fallback. Sensitive screens must be protected when the app enters the background without making ordinary UX unusable.

### 50. Device revocation versus remote wipe

Revoking a device immediately invalidates its server-side session, device token, entitlements and access to Core; mark it revoked/quarantined and reject new privileged requests. Revocation does not automatically erase local data.

Remote wipe/data deletion is a separate owner command with explicit confirmation, audit record and a configurable grace period where technically feasible. UI must state clearly: “Revoking access is not the same as deleting data.” An offline device receives the revocation at its next authenticated contact; short-lived credentials and key rotation limit the useful lifetime of stale access. Do not promise instantaneous offline wipe.

## V. Asset provenance and contributor governance

### 51. Third-party fonts, icons and graphic assets

Prefer system resources, original project-owned artwork and open-source assets with clear licenses. Every third-party asset must be recorded in `ASSETS_LEDGER.md` and the machine-readable asset ledger with at least: path, source URL, license/SPDX identifier, attribution requirement, download date, hash, permitted use and platform. Record original source and modifications. CI must check that newly introduced distributable binary assets have ledger entries and that recorded licenses pass the project's Apache-2.0 compatibility policy. Unknown provenance or unclear rights block inclusion. Include required notices/attribution in distributions.

The existing `docs/design/asset-ledger.csv` remains the machine-readable record; `ASSETS_LEDGER.md` is its human-readable policy and index.

### 52. DCO 1.1

Adopt Developer Certificate of Origin (DCO) version 1.1; do not require a CLA for MVP. Every non-merge commit authored by an external contributor must contain a `Signed-off-by: Full Name <email>` trailer matching the contributor's commit identity. Repository-owner-authored commits are exempt; a commit authored by an external contributor remains subject to DCO even if it is cherry-picked or committed by a maintainer. Document `git commit -s` and mandatory sign-off in CONTRIBUTING.md.

Add a repository-owned GitHub Actions DCO check that fails the PR when any applicable commit lacks a valid sign-off. Configure the DCO job as a required status check in branch protection before accepting external contributions. No merge may bypass a failed/missing DCO check. Any later CLA requirement needs a separate owner decision and legal review.

DCO text and terms: https://developercertificate.org/

## Follow-up implementation constraints

1. Update the owner decision queue so items 10 and 19 are marked resolved by this ADR; do not ask them again.
2. Reconcile the privacy, backup, Mother Desktop, deployment, asset and contribution documents with this ADR.
3. Keep implementation status honest: documentation acceptance is not proof of encryption, log redaction, archive restore, storage governor, remote-access checks, session lock, remote wipe or asset CI validation.
4. Before public external contributions are accepted, require a passing DCO check and make it a required branch-protection status check.
