# Agent orchestration authority boundary v0.1

**Status:** documentation contract only; no runtime or implementation approval.

## Authority
- An Agent is not an authority and cannot self-approve Owner, Device, Session or Permission.
- Mother Core is the sole authority. Core Lite is a dev/test harness only. Bridge is authenticated transport only.
- A model provider, tool provider, scheduler or agent process cannot grant itself privileges or override Mother Core policy.

## Effectful operations
- Every tool call that can cause an effect maps to the Operation contract.
- An idempotency key is required where an operation can have an effect.
- Authorization is rechecked at commit time against current Owner, Device, Session, Permission, scope and policy version.
- Security-critical effects require durable audit evidence; if required audit is unavailable, the protected transition is denied.
- A tool response or model statement is not a durable receipt. Client/agent cache is not authority.

## Privacy
- Do not log prompts, model outputs, credentials, secrets, chat payloads or owner memory content.
- Owner memory exposure requires explicit permission and a redaction boundary.
- No telemetry export by default; no external egress without explicit owner consent and redaction.

## Unknowns
Agent runtime, scheduler, tool protocol and storage mechanism remain **UNKNOWN / NEEDS_OWNER_DECISION**. No mechanism or runtime dependency is selected.

## Prohibited
No second authority, dual-write, silent cloud fallback or Stage 1/Stage 2 mixing.

**Rollback:** remove this documentation file.