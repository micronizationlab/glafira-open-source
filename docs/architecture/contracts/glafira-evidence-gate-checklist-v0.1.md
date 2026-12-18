# GLAFIRA Evidence Gate Checklist v0.1

**Status:** Intake and evidence checklist only. It does not approve dependencies or alter registry status.

Use one checklist per proposed block or library candidate. Record evidence links or concise references; do not copy secrets, owner content or restricted implementation details into the record.

## Candidate identity

- Candidate name and exact upstream project:
- Exact version/revision under review:
- License identifier and authoritative license evidence:
- Provenance / source origin:
- Maintainer and release provenance evidence:
- Proposed use and owning subsystem:
- Reviewer and review date:

## Evidence checklist

| Gate | Evidence required | Result |
|---|---|---|
| License evidence | Exact license text, SPDX identifier, license scope and relevant notices | UNKNOWN |
| Provenance | Authoritative upstream source and provenance evidence | UNKNOWN |
| Exact version policy | Immutable version/revision and update policy proposal | UNKNOWN |
| Runtime/build dependency | Explicitly classify runtime, build-time, development-only or documentation-only | UNKNOWN |
| Authority boundary | Demonstrate no second authority and Mother Core sole authority | UNKNOWN |
| Privacy impact | Data accessed, stored, transformed or exposed; minimization and redaction | UNKNOWN |
| Egress impact | Network destinations, external calls and consent requirements | UNKNOWN |
| Cloud fallback | Confirm no silent cloud fallback | UNKNOWN |
| Dual-write | Confirm no dual-write or parallel authority | UNKNOWN |
| Secrets handling | Confirm secrets and credentials are not logged, exported or embedded | UNKNOWN |
| Threat model | Relevant threats, trust assumptions, attack surface and mitigations | UNKNOWN |
| Restart durability | Evidence for required restart and crash behavior, without selecting a mechanism | UNKNOWN |
| Rollback path | Reversible removal/disablement and recovery evidence | UNKNOWN |
| Test evidence | Reproducible test scope, results and known gaps | UNKNOWN |
| Restore drill | Restore evidence where the candidate affects durable or authoritative state | UNKNOWN |
| Owner decision | Explicitly identify decisions that require owner approval | UNKNOWN |

## Status vocabulary

Use only the existing status vocabulary and evidence threshold:

- CANDIDATE
- NEEDS_OWNER_DECISION
- UNKNOWN
- BLOCKED
- EXISTING_REGISTERED_REFERENCE

A checklist result does not automatically promote a candidate. Absence of evidence remains UNKNOWN or BLOCKED as appropriate. Owner decisions must be explicit and traceable.

## Prohibited inference

- License presence alone does not approve use.
- A passing test does not establish authority compatibility.
- A documentation-only reference does not imply a runtime dependency.
- A candidate does not become accepted because it appears in this checklist.
- Do not change BLOCK_REGISTRY or ADR status through this checklist.

## Governance boundary

This checklist does not approve dependencies. It does not change BLOCK_REGISTRY status. It does not select implementation mechanisms.

No secrets, passwords, recovery keys, private keys, open session tokens, prompts, model outputs, chat payloads or owner memory content may be recorded here.
