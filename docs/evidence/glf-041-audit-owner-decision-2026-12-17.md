# GLAFIRA 041 — Audit owner decision packet

**Decision date:** 2026-12-17  
**Owner decision:** ACCEPTED — retention model B; legal hold A; reader role option 2; export option 2.  
**Scope:** Normative owner-policy record and implementation gates only. No audit writer, schema, storage or export implementation is authorized by this document.

## 1. Accepted owner decisions

### 1.1 Retention — separate periods by event class

The Owner selected separate retention periods. The following numeric operational defaults are supplied under the Owner's instruction to propose the values:

| Class | Retention default | Rationale |
|---|---:|---|
| SECURITY | 365 days | Supports investigation of authentication, abuse and security events without indefinite accumulation. |
| AUTHORITY | 7 years | Preserves a longer history for identity, permission, recovery and authority transitions. |
| OPERATION | 365 days | Supports operational dispute and replay investigation while limiting routine activity history. |
| DELIVERY | 90 days | Retains notification delivery/acknowledgement evidence for a bounded operational window. |

These are project policy defaults, not a legal opinion or a claim that the periods satisfy every jurisdiction, contract, regulated recordkeeping regime or limitation period. Before production use, the Owner/legal reviewer must validate them against the actual operating jurisdictions and obligations. Any later change must be versioned and must not silently rewrite existing records' retention metadata.

Retention starts from the event's immutable recorded timestamp. A legal hold suspends purge for the specifically held records. After hold release, ordinary retention is recalculated from the original event timestamp; records already past their retention deadline become eligible for the next controlled purge cycle.

### 1.2 Legal hold — option A

- Only the Owner may place or release a legal hold.
- A hold must identify a bounded record class, time range and/or opaque object reference.
- Hold creation/release is itself an audit event.
- Held records cannot be purged by ordinary retention processing.
- No auditor, client, support operator or external provider may create or release a hold.
- A hold does not grant read/export permission.

### 1.3 Readers — option 2

- Owner: read access to all audit classes.
- Security Auditor: read-only access to audit records, with no mutation, hold management, policy changes or export.
- No client, support operator or external provider access.
- Auditor identity and grant are assigned and revoked by the Owner. Access itself is audited.
- The Security Auditor role is not a second authority and cannot override Owner decisions.

### 1.4 Export — option 2

- Export is initiated only by the Owner.
- Export is redacted by an allowlist serializer; no raw database dump.
- The export must support bounded time range and event classes.
- Export generation and result metadata are audited.
- Passwords, recovery keys, private keys, bearer tokens, raw challenges, proof material, message/chat payloads, prompts, model output and free-form exception text are never exported.
- Security Auditor read access does not include export.

## 2. Invariants

1. Mother Core is the only audit writer.
2. Security-critical transitions fail closed if the required audit record cannot be durably committed: no state transition, success receipt or success response.
3. Audit records contain bounded structured metadata only; no arbitrary payload field.
4. The audit event and protected state transition must have one unambiguous commit outcome. The exact production transaction/persistence mechanism remains unselected.
5. Audit access, hold changes, export and purge are themselves auditable.

## 3. Implementation plan — not authorization to implement

1. Define versioned retention metadata and class-to-period mapping.
2. Define Owner-managed legal-hold records and hold lifecycle.
3. Implement Owner and Security Auditor read authorization, with auditor read-only enforcement.
4. Implement Owner-only bounded redacted export.
5. Add durable audit-write failure injection proving fail-closed/no-effect/no-receipt.
6. Add deterministic tests for hold/purge races, access denial, export redaction and audit-of-audit events.

**Gate:** do not implement durable storage, transaction coupling or production purge until the separate authority/persistence decision is resolved. SQLite remains a Core Lite candidate only.

## 4. Supersession and non-claims

This packet supersedes earlier statements that audit retention, legal hold, reader role and export choices were awaiting Owner selection. It does not close OQ-041-005 implementation or proof requirements. No database, authority, fencing, legal interpretation or production storage choice is made here.
