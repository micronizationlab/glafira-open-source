> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Preserved research only; not an active implementation plan. See [Experimental RRS archive](../README.md) and [ADR-0006](../../../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

> **OUT OF SCOPE v0.x — RESEARCH BACKLOG.** Preserved, not deleted. Re-entry requires an owner-approved ADR and a STATUS.md update.

# WS13 External Kadrovik — OSINT

**Status: research backlog only — outside scope v0.x.** No implementation or commercial launch is authorized by this document.

## 1. Product boundary

External Kadrovik is a standalone B2B/B2C service for lawful, purpose-limited research about organizations and, where legally justified, people using public and authorized sources. It is a customer-facing product; it is not the internal device-network workforce manager.

Potential customer groups include HR/recruiting, corporate due diligence, security/compliance teams, investors, and individuals checking their own public digital footprint. A user's curiosity alone is not sufficient authorization for intrusive profiling.

## 2. Product capabilities to evaluate

- Search public and lawfully accessible sources with source-specific adapters.
- Organization due diligence and public-record aggregation.
- Person-related checks only under a documented lawful purpose and proportionate scope.
- Digital-footprint review, with source timestamps and provenance.
- Evidence-linked reports that distinguish verified facts, source claims, inference, and unknowns.
- Confidence and freshness indicators; corrections and dispute workflow.
- Free/basic and paid/deeper report tiers, subject to owner-approved pricing and legal review.

Named source/tool candidates supplied for research:
- Maigret and Holehe;
- public FSSP materials;
- Fedresurs;
- GAS "Pravosudie";
- other official registries and public web sources.

These are candidates, not an instruction to scrape every source. For each source, verify official access terms, API availability, robots/rate limits, permitted purposes, personal-data rules, data quality, availability, and redistribution restrictions. Do not bypass authentication, CAPTCHAs, technical access controls, or source-imposed limits.

## 3. Safety, privacy and legal requirements

- Establish and record a lawful purpose and user authority before processing person-related data.
- Apply data minimization: collect only fields necessary for the approved purpose.
- Do not provide doxxing, stalking, harassment, account takeover, credential discovery, or bulk-targeting functionality.
- Treat email/username discovery and account-existence checks as high-abuse capabilities: require strict authorization, rate limits, anti-enumeration controls, and limited result disclosure; disable them if safeguards cannot be demonstrated.
- Exclude or specially protect sensitive personal data, minors' data, private contact details, precise location, credentials, and data obtained from leaks or unauthorized sources.
- Do not infer or score protected characteristics. Do not turn allegations, court filings, enforcement records, or unverified matches into definitive findings.
- Every material claim must link to its source, access date, identity-match rationale, and confidence. Show possible false matches and stale records.
- Provide correction, contest, deletion/retention, and audit mechanisms consistent with applicable law.
- Enforce tenant isolation, role-based access, purpose-bound access, encryption, access logging, retention limits, and breach response.
- Require legal review for each jurisdiction, source category, data transfer, report use case, and commercial distribution model before launch.

A risk score, if later approved, is decision support only. It must be explainable, evidence-based, contestable, tested for disparate impact, and must not make hiring, lending, investment, or other consequential decisions autonomously.

## 4. Suggested logical components (not implementation packages yet)

1. Request intake and purpose/authority gate.
2. Source registry and source-specific connectors.
3. Retrieval scheduler with rate limits and source terms.
4. Identity/entity resolution with match confidence and human review for ambiguous matches.
5. Evidence store with provenance, timestamps, retention and deletion.
6. Analysis/report builder with citations and uncertainty labels.
7. Abuse prevention, audit, tenant isolation and privacy controls.
8. Billing adapter to the separate token ledger; no direct token balance mutation inside the OSINT service.

Do not create implementation package shells until the service boundary, accountable owner, API contract, tests and deployment profile are approved.

## 5. Business model hypotheses

Freemium and token-priced report tiers are hypotheses only. The submitted examples (one or two basic checks; 50 tokens; 300–500 tokens for deeper reports) are not approved prices or token conversion rates.

Pricing must be based on actual source costs, compute, review effort, abuse risk, support, taxes/fees, refunds and margin. Token payment must use the authoritative WS15 ledger and an idempotent charge/refund contract. Never let a client or report service mint, transfer or directly edit balances.

## 6. Acceptance evidence before implementation

- Legal/source matrix for each data provider and jurisdiction.
- Abuse/threat model and misuse tests.
- Identity matching accuracy and false-positive evaluation.
- Evidence provenance, freshness and correction demonstration.
- Data minimization, retention, deletion and tenant-isolation tests.
- Explainability and fairness review for any scoring.
- Cost model and approved commercial/token pricing.
- Explicit owner decision recorded in ADRs.



## Explicit External Kadrovik boundary

External Kadrovik covers OSINT, candidate reports, company checks, B2B API and customer-facing legal disclaimers. This scope does not merge it with WS14 Internal trust scoring or device routing.

The baseline OSINT bot may read only public or specifically authorized sources. It must not access private personal data, leaked datasets, credentials, private accounts or unrelated user memory. Person-related candidate reports require a separately approved lawful purpose, proportionate data minimization, source-specific access terms, identity-match confidence, provenance, retention/deletion, correction and contestability. Legal disclaimers explain limitations; they do not replace a lawful basis or source authorization. External reports must not feed Internal Trust Score by default.

Commercial B2B API access requires tenant isolation, purpose-bound scopes, audit, quotas, retention and a contract that prevents onward use outside the approved purpose. All token charges/refunds use WS15; this service never edits balances directly.
