# Pairing explicit consent UX v0.1

**Status:** UX contract only; no enrollment mechanism selected.

## Required flow
1. QR scan displays a pending pairing request only. Scan alone never creates trust.
2. Show a safe device identity/reference, requested scopes, expiry information and a safe fingerprint/reference where available.
3. Explain what access is being requested in short, product-facing language.
4. Require an explicit owner confirmation action. No preselected consent and no silent pairing.
5. Until Mother Core confirms enrollment, show **Waiting for confirmation** / **Device not active**.
6. Rejection or cancellation closes the pending trust request; it must not leave an apparently trusted device.
7. A revoked device cannot self-restore. A new enrollment/identity procedure is required.

## Authority and privacy
- Mother Core is the sole authority; client UI and QR content are untrusted requests.
- Core Lite is a dev/test harness only. Bridge is authenticated transport only.
- No client-side authority, implicit permission inheritance or cloud fallback.
- Never display or log private keys, tokens, raw challenge secrets or recovery secrets.

## Unknowns
Certificate, TLS pinning, token, challenge, QR payload and fingerprint mechanisms remain **UNKNOWN / NEEDS_OWNER_DECISION**. The UX contract does not choose them.

**Rollback:** remove this documentation file.