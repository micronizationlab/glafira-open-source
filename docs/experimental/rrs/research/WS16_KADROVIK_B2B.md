> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Preserved research only; not an active implementation plan. See [Experimental RRS archive](../README.md) and [ADR-0006](../../../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

> **OUT OF SCOPE v0.x — RESEARCH BACKLOG.** Preserved, not deleted. Re-entry requires an owner-approved ADR and a STATUS.md update.

# WS16 Kadrovik B2B Campaign Platform

**Status: research backlog only — outside scope v0.x.** No implementation or commercial launch is authorized by this document.

## 1. Product boundary and service ownership

WS16 is the customer-facing B2B interface for purchasing and monitoring approved distributed-workforce tasks. It is distinct from WS13 External Kadrovik OSINT and uses WS14 Internal Kadrovik for opt-in worker execution, verification and reputation. WS15 alone owns balances, holds, charges, refunds and settlement.

Logical flow: B2B client → WS16 API/Gateway and tenant policy → campaign intake/validation → task decomposition and WS14 queue → verification/consensus → WS15 settlement authorization → result export and webhook delivery.

WS16 must not access worker devices directly, execute arbitrary customer code, bypass WS14 eligibility/consent gates, or write ledger balances. Campaign priority is a scheduling input subject to fairness, capacity and policy—not a way to bypass safety or consent.

## 2. Customer onboarding and tenant security

- Register a business tenant separately from an individual worker account. Verify company identity and authorized representatives proportionately to service risk and jurisdiction.
- Email verification alone is not company verification. API credentials are scoped, revocable, rotatable and never accepted as proof of legal identity.
- Use tenant isolation, role-based access, least privilege, audit trails, MFA for privileged roles, rate limits and per-tenant quotas.
- Issue API credentials only after the required verification gate. Store secrets hashed or in a dedicated secret manager; show them only at creation/rotation.
- A virtual wallet is a read-only WS15 account projection. WS16 cannot mint credits, set balances or create unapproved asset units.

## 3. Campaign creation and input contracts

Clients may create campaigns through a visual builder, CSV/JSON import or versioned API. Imports require schema validation, size/row limits, duplicate detection, malware/content scanning where applicable, and a preview before activation.

Illustrative request (not a finalized API contract):

~~~http
POST /api/v1/b2b/campaigns
Authorization: Bearer <scoped-api-key>
Idempotency-Key: <client-generated-unique-key>
Content-Type: application/json
~~~

~~~json
{
  "name": "Packaging defect labeling",
  "task_type": "IMAGE_LABELING",
  "validation_level": "CROSS_CHECK_3",
  "reward_policy_id": "approved-policy-reference",
  "payload_template": {
    "image_ref": "{input.image_ref}",
    "question": "Is the package damaged? (yes/no)"
  },
  "input_schema_version": 1,
  "budget": {
    "asset_code": "owner-approved-asset",
    "max_amount_units": 150000
  }
}
~~~

The initial sketch's `reward_per_task` is intentionally not retained as an ambiguous client-controlled amount. Separate customer price, worker compensation, verification cost, platform fee, taxes and reserves. A client may select only an owner-approved reward/quality policy identifier; the server calculates a quote and maximum exposure. Never trust a client-supplied unit price or asset conversion.

Validation levels are policy aliases, not guarantees:
- `STANDARD`: one eligible assignment where task risk permits, with deterministic/control checks as required.
- `CROSS_CHECK_3`: independent multi-worker verification for task classes whose ambiguity and cost model support it.
- `EXPERT`: qualified independent expert review and escalation policy for eligible task classes.

The names, assignment counts, Trust Score gates and pricing multipliers remain configurable candidates. The UI must explain that confidence is calibrated per task class and that some outputs may be ambiguous or require human review.

## 4. Budget reservation, holds and payment boundary

Before activation, WS16 obtains a quote and WS15-authorized reservation/hold. The UI may describe this as a reserved campaign budget, but must not call it legally regulated escrow or conditional deposit until the custody/escrow structure, provider, jurisdiction and legal obligations have been reviewed and approved.

- WS15 records available/held/settled/refunded amounts in its authoritative double-entry ledger.
- Charge only according to an approved settlement rule for accepted, verified deliverables; rejected, ambiguous, cancelled and disputed work follows explicit policy.
- Release unused reservations and process refunds/reversals through WS15, preserving linked immutable history.
- Fiat top-up providers (including any candidate payment gateway) and crypto rails are unselected. Crypto support, custody, AML/KYC, sanctions, tax, consumer disclosures and payment licensing require separate legal/accounting decisions.
- No exchange rate such as one token equals one ruble, token price, issuance or margin is approved by this proposal.

## 5. Campaign monitoring and geographic reporting

Dashboard metrics may include accepted input count, assigned/completed/verified/ambiguous/rejected counts, queue depth, throughput over a stated interval, retry count, verification-mode distribution, calibrated quality metrics and budget reserved/settled/remaining.

Metrics must define their denominator, time window, freshness and status semantics. "Consensus rate" is not equivalent to accuracy; "antifraud rejection" is not automatically proof of fraud. Do not display a fixed accuracy claim or live throughput promise without measured service-level evidence.

Geographic reporting is optional and must use coarse, aggregated, privacy-reviewed location data only where lawful, necessary, consented and relevant to a task's declared purpose. Do not expose worker IP addresses, precise location, individual device pins, residential identity or raw network telemetry to customers. Network class/region is not proof of a residential identity or location. No task may require a worker to misrepresent their location or bypass platform/network restrictions.

## 6. Results, quality reports and webhooks

Completed deliverables can be exported as CSV/JSON or retrieved through a scoped API. Webhooks are notifications, not the authoritative result store. Support signed delivery, retries, idempotency, event ordering metadata, replay protection, delivery logs, secret rotation and a customer-visible redelivery mechanism.

Illustrative event:

~~~http
POST https://customer.example/webhooks/glafira
Content-Type: application/json
X-Glafira-Event-Id: evt_...
X-Glafira-Signature: <signature>
~~~

~~~json
{
  "schema_version": 1,
  "event_id": "evt_...",
  "event_type": "campaign.task.completed",
  "created_at": "2026-01-01T12:00:00Z",
  "campaign_id": "cmp_...",
  "task_id": "tsk_...",
  "status": "COMPLETED",
  "result": {
    "answer": "yes",
    "confidence": 0.98
  },
  "execution_time_ms": 4500
}
~~~

The confidence value is illustrative. It must be labeled as a calibrated estimate only when benchmark evidence supports that interpretation; otherwise expose the metric definition and avoid implying a probability of correctness. Do not disclose internal Trust Scores, device identifiers, fraud heuristics, validator identities or protected evidence in customer payloads.

Use a durable outbox so a committed result cannot be lost between database commit and webhook dispatch. Retry transient failures with bounded exponential backoff and jitter; preserve event ID across retries. Clients must deduplicate by event ID. Webhook destinations require SSRF defenses: HTTPS policy, DNS/IP validation on every connection, block private/link-local/metadata ranges, redirect restrictions, egress controls and secret-safe logs. Support endpoint verification and rotation.

A Quality Report may include scope, sample size, task and schema versions, validation policy/version, completed/ambiguous/rejected counts, missingness, agreement/disagreement rate, calibration evidence and limitations. Do not issue a "certificate" asserting reliability, triple validation or ML suitability unless the exact claim is supported by auditable evidence and an approved certification policy. A descriptive report is not a legal certification.

## 7. Sensitive-data and prohibited-use gates

Campaigns involving passports, identity documents, biometrics, health, financial credentials, minors or other sensitive/high-impact data are not eligible for generic distributed personal-device processing by default. The passport authenticity example is a research scenario only, not launch scope. Before any such workload: establish lawful authority and purpose, jurisdiction and transfer rules, data-controller/processor roles, minimization, encryption, access controls, retention/deletion, incident response, human oversight and independent security/legal review. Raw identity documents must not be distributed to opted-in BYOD workers absent a separately approved and demonstrably necessary safeguarded design. Do not infer identity, authenticity or fraud from a weak consensus alone.

Do not accept tasks for doxxing, stalking, credential discovery, unauthorized surveillance, unlawful discrimination, bypassing access controls, or other prohibited processing. Customer payloads and URLs are untrusted; defend against prompt injection, malicious files, SSRF, malware, data exfiltration and cross-tenant access.

## 8. Logical components and stack neutrality

1. B2B API Gateway and tenant/authentication service.
2. Campaign builder, import validation and schema registry.
3. Quote/budget reservation adapter to WS15.
4. Campaign planner and task decomposition service.
5. WS14 scheduler/verification integration.
6. Metrics/read-model service with privacy-safe aggregation.
7. Result export and scoped retrieval API.
8. Webhook outbox, signer, dispatcher and delivery console.
9. Quality-report generator and evidence/provenance service.
10. Audit, abuse prevention, retention and tenant-isolation controls.

Celery, Redis, PostgreSQL, a specific payment provider, PDF generator and webhook implementation are candidates only. Select them only after requirements, threat model, deployment cost, failure semantics, operational support and platform compatibility are measured. A queue must support durable delivery, idempotency, backpressure, retries, dead-letter handling and recovery; a specific product name does not establish these properties.

## 9. Commercial and performance claims

Examples such as 10,000 tasks, 120 tasks/minute, 5,000 active devices, four-hour completion, a 25-token customer price, 15-token worker reward, a one-token/one-ruble conversion and a stated gross margin are illustrative arithmetic, not forecasts or approved commercial terms. Model worker availability, task duration, duplication factor, verification overhead, retry/rejection rates, network/data costs, platform fees, support, taxes, fraud loss and capacity limits before quoting customers.

No "5–10x better", "always faster than freelancers", "95%+ guaranteed", or zero-cost infrastructure claim is approved. Run representative pilots with ground truth, confidence calibration, correlated-error/collusion tests, throughput distributions and cost accounting. Publish only measured service-level objectives with exclusions and remedies.

## 10. Acceptance gates before implementation

- Tenant verification, role/credential lifecycle, tenant isolation and audit tests.
- Campaign schema/version validation, import limits, duplicate and idempotency tests.
- Quote, budget reservation, concurrent spend limits, hold/release/refund/reversal reconciliation with WS15.
- WS14 policy enforcement, consent, task-class eligibility and independent verification tests.
- Webhook signature, replay/deduplication, retry/outbox, endpoint rotation, SSRF and delivery-recovery tests.
- Privacy-safe metrics and geographic aggregation review.
- Sensitive-data threat model, legal basis, retention/deletion and incident-response tests.
- Quality report provenance, statistical calibration and claim review.
- Load, backpressure, failure recovery, queue-drain and cost-per-verified-result tests.
- Owner-approved ADRs for all runtime, payment, custody, pricing and data-residency decisions.
