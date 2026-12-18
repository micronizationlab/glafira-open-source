# Observability and Redaction Contract v0.1

**Status:** Documentation contract; retention durations and implementation mechanisms remain UNKNOWN.

## Principles

- Logs are local-first.
- Redaction occurs before any export.
- Telemetry export is consent-gated and is not enabled by default.
- No external egress occurs without explicit owner consent and redaction.
- Mother Core remains the sole authority for shared state. Observability systems, agents, models and providers are not authorities.
- Audit metadata is distinct from application content and must not become a content-logging channel.
- Audit unavailability fails closed for security-critical transitions.

## Forbidden fields

The following must never be written to logs, telemetry, diagnostic exports or ordinary audit metadata:

- passwords;
- recovery keys and backup keys;
- private keys;
- open session tokens and credentials;
- raw challenge secrets;
- owner memory content;
- chat payloads;
- prompts;
- model outputs.

Do not log secret-bearing request bodies, authorization headers, raw pairing QR payloads or unredacted exception context.

## Permitted metadata boundary

Subject to authorization and redaction, operational records may contain only the minimum metadata needed to explain a state transition, such as:

- opaque, non-secret operation identifier;
- event type and outcome;
- coarse timestamp metadata where clock safety is not being asserted;
- actor/device references that are non-secret and appropriately scoped;
- policy/version reference;
- safe failure class;
- correlation identifier generated independently of secrets.

Correlation IDs must not encode, derive from or reveal secrets, tokens, credentials, personal content or prompt material.

## Symbolic retention classes

| Class | Intended category | Duration |
|---|---|---|
| SECURITY | Security-relevant metadata | UNKNOWN; owner decision required |
| AUTHORITY | Identity, permission and authority transitions | UNKNOWN; owner decision required |
| OPERATION | Operation lifecycle metadata | UNKNOWN; owner decision required |
| DELIVERY | Delivery/notification obligation metadata | UNKNOWN; owner decision required |

These are symbolic classifications only. They do not choose storage, retention durations, deletion jobs or archival mechanisms.

## Failure and delivery boundaries

- Security-critical transition requiring an audit record is denied if the required audit capability is unavailable.
- A notification obligation is distinct from successful notification delivery.
- Delivery failure must not erase or rewrite the underlying obligation or authority outcome.
- Logs and telemetry do not establish operation success or durable acknowledgement.

## Export controls

- Telemetry export is disabled by default.
- Explicit owner consent is required for any export.
- Redaction is completed before export, not delegated to the remote recipient.
- No external model/provider egress is permitted without explicit owner consent and the applicable redaction boundary.
- Export must not contain secrets or owner content.

## Non-goals

No audit storage, database, cryptographic, transport, notification delivery, retention duration, clock safety or backup mechanism is selected. This document does not alter ADR or BLOCK_REGISTRY status.
