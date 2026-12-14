# ADR-0024: Separately signed Core Lite release candidate

- **Status:** Accepted — within the standing Stage 1 delegation in AGENTS.md
- **Date:** 2026-12-14
- **Related issue:** #589
- **Consumer:** #303 Core Lite update coordinator
- **Prerequisites:** #293 signed Tauri updater pipeline and #295 restore-generation staging API (both merged)

## Context

The protected Windows release currently signs the Tauri NSIS updater bundle. The Mother Core Windows reusable workflow separately builds and smoke-tests the frozen Core Lite executable, but uploads it only as a CI artifact. A signed Desktop installer is not a standalone authenticated Core Lite generation, and a CI artifact is not a durable update source.

Issue #303 needs a separately verifiable candidate before it can safely stage and replace a Core Lite process generation. The release pipeline already has a protected signing key, a public verification key, Tauri's Minisign signer, and rsign2 verification. The proposed change reuses those blocks rather than creating another key or signer.

## Proposed decision

- Extend the existing Mother Core Windows reusable workflow with a build_desktop input that defaults to true. The release caller sets it to false so the same tested Core Lite packaging job runs without building a second Desktop installer.
- Package only the existing PyInstaller onedir output: GLAFIRA-Core-Lite.exe and its _internal runtime directory. Reject extra root files, links/reparse points, secret-like files, mutable databases and build diagnostics.
- Produce a deterministic ZIP with sorted paths, normalized timestamps, fixed file modes and an internal core-lite-release.json containing schema version, SemVer, platform, executable path and SHA-256/size for every runtime file.
- Sign the exact ZIP with the existing TAURI_SIGNING_PRIVATE_KEY and password using Tauri CLI signer sign with --app-version set to the release SemVer. Do not create or rotate a second signing key.
- Verify the signature with rsign2 and the configured TAURI_UPDATER_PUBLIC_KEY before any upload. Independently require exactly one Minisign trusted comment containing the exact app-version; the verifier authenticates the trusted comment as part of the signature.
- Publish the archive, .sig sidecar and core-lite-latest.json as separate GitHub Release assets. The external manifest contains the immutable version-tag URLs, platform, SHA-256, byte size and internal manifest path.
- Preserve the existing Desktop NSIS signature and latest.json unchanged. Keep release write permission isolated to the existing publish job.

## Reuse-first evaluation

| Capability | Existing block | Proposed use |
|---|---|---|
| Core Lite build and smoke test | Mother Core Windows reusable workflow | Add a default-on build_desktop switch; call it with false for Core Lite-only release input |
| Signing key and version-bound signature | Tauri CLI signer and protected TAURI_SIGNING_PRIVATE_KEY | Sign the Core Lite ZIP with the existing key and exact SemVer |
| Signature verification | Existing rsign2 0.6.6 release verification | Verify the Core Lite archive and trusted comment before upload |
| Release publication | Existing least-privilege GitHub Release publish job | Add three Core Lite assets without changing Desktop updater assets |
| Manifest validation | Existing create_tauri_update_manifest.py SemVer/repository rules | Reuse the same SemVer and repository validators; keep Core Lite manifest schema separate |

## Alternatives considered

- **Treat the signed NSIS installer as the Core Lite candidate:** rejected; it authenticates a Desktop installer package, not a separately staged Core Lite generation or its update lifecycle.
- **Use the unsigned Mother Core CI artifact:** rejected; artifacts have limited retention and are not authenticated release candidates.
- **Create a second Minisign key:** rejected; it adds key provisioning, rotation, revocation and recovery work without improving the current trust boundary.
- **Publish an unsigned ZIP with only SHA-256:** rejected; a hash supplied beside an unauthenticated download does not authenticate the publisher.
- **Build Core Lite a second time inside the release workflow:** rejected; the existing tested reusable workflow is the source of truth and avoids a divergent packaging path.

## Security and failure policy

- The Core Lite build job has no signing secrets and remains read-only.
- The signing job runs only for a protected SemVer tag whose commit is an ancestor of main.
- Missing or malformed signing material, missing candidate, empty signature, public-key mismatch, signed-version mismatch, malformed internal manifest or unexpected archive content fails closed.
- No unsigned Core Lite archive is uploaded, and no release asset is published before both Desktop and Core Lite signatures are verified.
- The public key remains the same configured Tauri updater public key. The private key remains only in protected GitHub Actions secrets.
- The archive's internal file manifest is authenticated by the signature over the whole archive. The external download manifest is treated as untrusted metadata; the consumer must verify the artifact signature and compare the signed internal manifest before staging.

## Independence boundary

This ADR covers release candidate construction and distribution only. It does not implement #303 owner confirmation, candidate download, process replacement, backup/restore, rollback, or transaction state. Those remain separate code and approval boundaries.

## Verification and limits

Python tests cover deterministic packaging, path/link rejection, internal file hashes, manifest schema and signed-version matching. Workflow tests cover the reusable Core Lite-only build, least-privilege signing/publish separation and verification-before-upload ordering. The actual protected signing run cannot be exercised in pull-request CI because signing secrets are intentionally unavailable there; the first protected tag release remains a release acceptance gate.

The standing Stage 1 delegation in `AGENTS.md` authorizes GLAFIRA to validate and merge this bounded release-workflow change without per-SHA owner attestation. This does not bypass protected-tag conditions, signing-secret isolation, signature verification, DCO, required CI or `main` branch protection.
