# Desktop lockfile deferred-output policy — implementation preflight

**Issue:** #668  
**Task:** desktop-lockfile-deferred-output-policy-668  
**Reviewed main:** 88d361ff5ef5ed80e31fc4d80e974d524ebcf65d

## Problem

The Desktop lockfile task must promote two files from a previously successful, exact-SHA GitHub Actions artifact. The task-output validator currently rejects the task before the trusted promotion workflow can create those files. Requiring the outputs in the PR head and requiring the same outputs to be generated only after PR validation forms a deadlock.

## Narrow exception

Only this task is eligible:

- task ID: desktop-lockfile-baseline-513
- idempotency key: desktop-lockfile-baseline-513-v1
- deferred outputs:
  - apps/mother-desktop/package-lock.json
  - apps/mother-desktop/src-tauri/Cargo.lock
- source run: 49458677017
- source SHA: 0678c17a35dd1b8cd4861c89b30048c6322c0fee
- source branch: fix/desktop-workflow-input-context-2026-12-15
- artifact ID: 16841801290
- artifact name: GLAFIRA-Desktop-Dependency-Lock-Baseline
- artifact digest: sha256:d21c84612b7d1f6cc24c1fe2f8789095ad9ea2312ec0ccc3f1cbcbc07ed8061c
- target branch: maintenance/desktop-lockfiles-513
- promotion workflow: .github/workflows/desktop-lockfile-baseline.yml

## Security design

1. The validator reads the deferred allowlist from the base revision, not the PR head. A PR cannot add its own exception and use it in the same PR.
2. The task ID and idempotency key must both match exactly.
3. The exact two deferred paths must also be in required_output_paths and task allowed_paths, and must not match forbidden_paths.
4. Both paths must be absent from the base tree, head tree and PR diff. A PR cannot hand-author or pre-stage the files and claim a trusted promotion.
5. Every other required output retains the current strict checks: safe path, allowed/forbidden match, regular blob, present in PR head and new output present in the effective diff.
6. The promotion workflow separately validates the exact run, source SHA/branch, artifact ID/name/digest/expiry, manifest parity and maintenance branch before writing.

## Two-step rollout

- This PR adds the base-policy allowlist and validator/test support. It does not change workflows or lockfiles.
- A later, separate PR migrates task #513 to schema 1.3.0 with explicit outputs and the matching idempotency key. Only after that PR passes the new base policy can the trusted workflow promote the exact artifact.

## Exclusions

No broad wildcard or generic deferred-output mode, no schema relaxation, no changes to CI workflows, no lockfile generation, no app manifests/dependencies, no production source and no 047/042 work.
