# GLAFIRA 041 — Owner authentication and recovery transition inventory

**Inspection date:** 2026-12-17. Evidence only; no final event catalogue or policy changes.

| Transition family | State touched | Security significance | Integration gap |
|---|---|---|---|
| Owner bootstrap/setup | Owner credential and setup metadata | Establishes initial Owner authority | No direct AuditJournal/outbox call found |
| Owner login | Owner auth session | Establishes authenticated Owner session | No direct AuditJournal/outbox call found |
| Owner logout/session revoke | Auth session revocation | Ends Owner authority session | No direct AuditJournal/outbox call found |
| Owner session renewal | Session replacement/expiry state | Extends active session within absolute deadline | No direct AuditJournal/outbox call found |
| Recovery start/challenge | Recovery metadata and challenge state | Initiates restricted recovery path | No direct AuditJournal/outbox call found |
| Recovery completion | Owner credential/session/recovery state | Restores Owner control | No direct AuditJournal/outbox call found |
| Recovery-key rotation | Recovery-key verifier and receipt | Changes recovery capability | No direct AuditJournal/outbox call found |
| Owner action proof | One-time action proof | Step-up evidence for scoped operation | No direct AuditJournal/outbox call found |

For each transition, an accepted event contract must settle event class/type, actor representation, allowed metadata, policy revision and whether a notification is required. Never store passwords, recovery keys, verifier values, challenge nonces, proofs, session tokens or secret material in Audit metadata.

The failure contract must specify whether an Audit append failure prevents source commit and whether a success receipt is withheld. If a transition spans multiple stores, document the actual transaction boundary rather than claiming atomicity.

## Non-decisions

No final Audit catalogue, notification recipients, generic step-up tiers/factors/freshness/TTL, or production authority/fencing/persistence is selected. No runtime behavior is changed. PR #899 remains Draft; 047 and 042 remain paused.
