# Runbook: VPN Entitlement Failure

**Default severity:** SEV2; SEV1 if unauthorized access, key exposure or broad compromise is suspected.
**Autonomy:** no automatic entitlement issuance, extension, key rotation or policy bypass.

1. Deny new activations for the affected flow if authorization integrity is uncertain.
2. Preserve sanitized request IDs, Core decision, payment/settlement reference, entitlement state and policy version.
3. Check authoritative Core approval, settled token spend or verified payment confirmation, expiry and revocation history.
4. Treat client entitlement claims as untrusted; verify server-side authority and issuer/signature chain.
5. Escalate suspected forgery, key exposure or unauthorized access to human security owner immediately.
6. Apply only explicitly approved containment/revocation bound to the exact target.
7. Add/execute negative tests for forged, expired, replayed and revoked entitlements.
8. Resume only after security review and owner approval.

**Exit gate:** entitlement reconciled, audit event present, negative tests pass and owner approves resume.
