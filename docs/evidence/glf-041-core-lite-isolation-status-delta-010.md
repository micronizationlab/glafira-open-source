# GLAFIRA 041 — Core Lite isolation status delta 010

**Snapshot:** 2026-12-17  
**Scope:** correct the latest closeout status using already-merged PR #919/#922.  
**Disposition:** OQ-041-015 CLOSED for the Core Lite executable loopback-only network boundary; 041 remains INCOMPLETE.

## Merged evidence

- PR #919 merged at `f2fd6546bd846c2e00bba0e80f7f3780662074b8`; PR #922 is the companion closure evidence.
- `config.py` enforces the local profile and `GLAFIRA_CORE_HOST=127.0.0.1`. Legacy Bridge host, port, TLS certificate and TLS key environment settings are ignored; no Bridge listener is enabled in the local Core Lite profile.
- `__main__.py` binds only one validated loopback control listener and does not create a second non-loopback Bridge socket/TLS server.
- `test_bridge_transport.py` verifies the disabled legacy settings, port-only configuration cannot enable a listener, and the entrypoint binds only loopback.

## Boundary of closure

This closes only the **Core Lite executable network-isolation discrepancy** recorded in #910. It does not prove production Mother Core deployment isolation, authenticated Android rollout, production TLS trust/SPKI pins, server authority, persistence, fencing or multi-instance behavior. In-process ASGI tests of Bridge routes are not evidence of a remotely bound listener.

## Remaining 041 gates

Audit retention/access/export/legal-hold/deletion; recovery notification delivery semantics; policy revision persistence/propagation; Android SPKI/hostname/provenance; Device key rotation; per-action step-up acceptance; production authority/persistence/fencing/database decisions; DeepSeek control review.

**041 remains INCOMPLETE.** DeepSeek control review remains **NOT_PERFORMED**. Do not select PostgreSQL. 047 and 042 remain paused.
