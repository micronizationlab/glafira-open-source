# GLAFIRA 041 — Generic step-up risk matrix owner decision packet

**Decision date:** 2026-12-17  
**Owner decision:** ACCEPTED — risk-tiered matrix (option C).  
**Scope:** Proposed action classification and proof gates. The Owner selected a risk-matrix model; exact action-to-tier mapping and proof requirements below are implementation-planning proposals, not silently approved universal proof settings.

## 1. Proposed risk tiers

| Tier | Risk profile | Candidate action classes | Candidate requirement |
|---|---|---|---|
| R0 — Read | Read-only, no security or authority mutation | Ordinary state/status reads | Existing authenticated session and live read grant; no additional step-up by default. |
| R1 — Bounded | Reversible, bounded-impact changes | Low-risk preferences and non-security settings | Existing authenticated session and live scoped grant; step-up only if the operation crosses a higher-risk boundary. |
| R2 — Sensitive | Security-relevant or consequential but bounded changes | Permission narrowing, audit export, planned Device key rotation initiation, selected Device administration | Fresh Owner step-up bound to session, exact action and target object; one-time proof. Proof method and TTL are specified per action. |
| R3 — Critical | Identity/recovery/security-root or high-impact irreversible changes | Recovery-key replacement, critical permission grant/escalation, security-policy changes, authority transfer | Strongest action-specific Owner reauthentication/proof ceremony, explicit target binding and one-time consumption. Exact factor combination remains to be assigned per action; no multi-person approval is implied. |

This is a starting classification for the action inventory, not a claim that every listed operation already exists or is currently classified.

## 2. Existing proof is narrow

The existing `device.revoke` flow uses fresh Owner password verification and a one-time proof bound to the Owner session, action and exact Device ID, with a 60-second TTL. This is evidence for that action only.

Do not generalize its proof format, password requirement or 60-second TTL to R0–R3 or to other actions without an action-specific contract. The risk matrix controls the decision structure; it does not make one universal step-up token.

## 3. Required action register

Before implementation, create an authoritative action register with, at minimum:

- stable action identifier and target object type;
- risk tier and rationale;
- whether Owner, Device or both can initiate;
- required live permission/grant;
- proof factors and freshness requirement;
- session/action/object binding;
- proof TTL and one-time/replay semantics;
- effects of session renewal, policy revision, revocation and absolute expiry;
- audit event and notification obligation;
- denial behavior and no-effect/no-receipt proof.

Any action not present in the register defaults to the least-privilege denial path for privileged mutation; it must not inherit a neighboring action's proof policy by guesswork.

## 4. Implementation plan — not authorization to implement

1. Inventory all security-sensitive API actions and permission transitions.
2. Propose a risk tier for each action with explicit rationale.
3. Map the tier to proof factors and freshness individually.
4. Cross-check with the seven-day absolute session ceiling, policy-version enforcement, Device key rotation, audit and notification decisions.
5. Obtain Owner acceptance of the complete action register before generic step-up implementation.
6. Implement and test each action family as a separately scoped task; prove wrong-target, stale-proof, replay and concurrent-consumption denial.

**Gate:** do not implement a generic step-up framework or change existing device.revoke semantics until the action register and per-action proof requirements are accepted. Authority/fencing and production persistence remain separate decisions.

## 5. Supersession and non-claims

This packet supersedes the prior statement that the overall step-up model was undecided. OQ-041-009 remains open for exact action classification, proof mapping, runtime implementation and tests. The Owner has selected the risk-matrix approach, not approved every candidate tier assignment or proof value in this proposal.
