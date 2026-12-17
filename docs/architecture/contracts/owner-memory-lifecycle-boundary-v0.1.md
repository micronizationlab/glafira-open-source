# Owner memory lifecycle boundary v0.1

**Status:** documentation contract only; lifecycle implementation is not selected.

## Owner control
- Owner memory is owner-controlled. Access, correction, retention, export and deletion are subject to explicit owner control.
- Automatic extraction is **off by default**.
- Retention policy is owner-controlled; retention durations and enforcement mechanism remain **UNKNOWN** pending owner decision.
- Export requires explicit consent and redaction before export.
- No telemetry export by default.

## Authority separation
- Memory content is information, not authority.
- A memory record cannot create, extend or restore an Owner, Device, Session or Permission.
- Mother Core remains the sole authority. Core Lite is a dev/test harness only. Bridge is authenticated transport only.
- Cached memory or search results never authorize an operation.

## Privacy and security
- Do not include chat payloads, prompts, model outputs, credentials, passwords, recovery keys, private keys or session tokens in exported telemetry.
- External egress requires explicit owner consent and a redaction boundary.
- Backup/restore must not resurrect revoked identity or unauthorized memory access.

## Unknowns
Search/index mechanism, retention enforcement, deletion propagation and backup representation remain **UNKNOWN / NEEDS_OWNER_DECISION**. This document does not select persistence, database, encryption or storage mechanisms.

**Rollback:** remove this documentation file.