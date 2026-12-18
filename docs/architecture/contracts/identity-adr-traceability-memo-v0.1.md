# GLAFIRA identity ADR traceability memo v0.1

**Status:** documentation-only traceability memo; exact controlling ADR identity remains NEEDS_OWNER_DECISION.

## Observed repository records

The ADR index at `docs/architecture/adr/README.md` identifies **ADR-0049** as “Localization & Dynamic Layout Contract (GLF-CAN-137)” with status Proposed — owner selection recorded.

The canonical `docs/governance/BLOCK_REGISTRY.md` refers to **ADR-049** as the owner selection for the Core-owned central Mother identity boundary (GLF-BLK-041). The registry describes one Core-owned owner identity authority across Desktop, Android and server, with device enrollment, session lifecycle, revocation, recovery and authorization delegation.

The identity transition contract and proposed GLF-BLK-041 draft also use the ADR-049 reference in the identity context. These strings are not sufficient evidence that ADR-0049 and ADR-049 identify the same record.

## Traceability conclusion

**ADR-0049 and ADR-049 must not be treated as the same record without explicit owner confirmation.** The exact controlling ADR ID/artifact for GLF-BLK-041 remains `NEEDS_OWNER_DECISION`.

The identity authority boundary is otherwise grounded in the accepted owner decisions recorded in the ADR index:
- ADR-0010 — Mother Core authority and authenticated clients;
- ADR-0011 — Core Lite development/test harness only;
- ADR-0012 — offline operation protocol, durable ACK and idempotency;
- compatible identity/session portions of ADR-0013 — device pairing and scoped sessions;
- compatible owner-authentication portions of ADR-0016;
- compatible Stage 1 owner/chat authority and consent portions of ADR-0020;
- compatible Bridge wire-contract portions of ADR-0026.

This memo does not expand those decisions or resolve conflicts between artifacts.

## Owner decision options

The owner should choose and record one disposition:

1. Confirm that GLF-BLK-041 refers to a separate ADR-049 artifact.
2. Correct the reference in BLOCK_REGISTRY to the exact controlling artifact.
3. Create and accept a separate ADR for central identity owner selection.
4. Explicitly reject the current ADR-049 reference as inaccurate and provide the controlling record.

Until then, preserve `NEEDS_OWNER_DECISION`; do not infer an ADR number or rewrite historical references.

## Change boundary

- No ADR status is changed.
- No BLOCK_REGISTRY status or content is changed.
- No implementation mechanism, persistence, database, token, challenge, locking, crypto, key custody or runtime dependency is selected.
- Mother Core remains the sole authority; Core Lite remains dev/test harness only; Bridge/API remains transport only.
- No code, dependencies, lockfiles, CI/workflows, Settings or production UI are changed.

## Rollback

Remove this single documentation file.