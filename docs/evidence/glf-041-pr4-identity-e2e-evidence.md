# GLAFIRA 041 PR 4 — end-to-end evidence

## Scope

Owner → Device → Session → Permission lifecycle using existing Mother Core API routes only. This evidence is intentionally independent of PR 3 recovery-key behavior.

## Test

- Module: `apps/mother-core/tests/test_identity_e2e.py`
- Test: `OwnerDeviceSessionEndToEndTests.test_owner_device_session_permission_and_revocation_end_to_end`
- Command: `PYTHONPATH=apps/mother-core/src python -m unittest discover -s apps/mother-core/tests -p 'test_identity_e2e.py'`

## Evidence status

- Task JSON and reuse-first preflight: committed before test implementation.
- Test execution: pending CI.
- Mother Core full unit/regression suite: pending CI.
- DCO / policy checks / required-ci: pending CI.

## Privacy boundary

The test uses ephemeral test-only credentials and generated Ed25519 keys. This note contains no credentials, tokens, private keys, signatures, raw challenges, owner content, prompts, model output or personal data.

## References

- PR #890 — policy and sessions.
- PR #891 — enrollment and proof-of-possession.
- GLAFIRA 041 Identity Transition Contract Suite v0.1, pinned at `bf36c1ff1a5a481897d59924e1a5f935d65fec9e`.
