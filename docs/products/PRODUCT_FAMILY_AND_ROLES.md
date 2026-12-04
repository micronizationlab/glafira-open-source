# Product family and specialist role catalogue

**Status:** migrated requirements baseline from GLAFIRA AI HUB; design/specification only. No product in this document is declared implemented or production-ready.
**Authority:** owner-approved direction in the legacy project; all implementation remains subject to the current repository's architecture, security, legal, privacy and release gates.

## Product family: Русская распределённая сеть (РРС)

РРС is the umbrella ecosystem. GLAFIRA is its AI coordination platform; Token is the internal service-credit and settlement domain; Кадровик is a specialist knowledge product; ВодородАктив is an owner business/product domain. They must remain separately scoped, with explicit contracts and data ownership.

| Product/domain | Stable ID | Purpose | Status in this repository |
|---|---|---|---|
| GLAFIRA | `glafira` | Owner-controlled AI assistant, clients, Mother/Core, Desktop and Agent | Platform foundation; implementation gated by WBS |
| ВодородАктив | `hydrogen-active` | Owner's hydrogen-related products, scientific evidence, product catalogue and commerce support | Knowledge/specification only |
| Кадровик | `hr-intelligence` | Professional contact and organization intelligence, relationship timeline and follow-up organizer | Knowledge/specification only |
| Token | `token-network` | Internal utility unit, authoritative wallet/ledger, network service tariffs and verified contribution rewards | Research/specification only; no real-value claims or live settlement |
| РРС network | `rrs-network` | Shared identity, devices, approved compute/workforce and service exchange | Architecture/research only |

## ВодородАктив — product knowledge boundary

Purpose: maintain a source-grounded product and science knowledge pack for hydrogen-related products and the owner's commercial activity.

Knowledge areas to prepare:
- Product catalogue, SKU/packaging, ingredients/materials, specifications, batch/quality records and current stock — only from owner-approved source records.
- Scientific evidence library: peer-reviewed papers, systematic reviews, clinical guidance and official standards; capture DOI/URL, publication date, study type, population, limitations and evidence quality.
- Mechanism versus demonstrated human outcome must be kept distinct. A chemical mechanism or in-vitro result is not proof of clinical benefit.
- Approved product descriptions, instructions, contraindications/warnings, claims substantiation and marketplace requirements.
- Customer questions, FAQ, returns/complaints and sales-channel content, separated by brand and channel.
- Business analytics: marketplace traffic, conversion, inventory and margin only when connected source data is available.

Boundaries:
- No invented composition, certification, efficacy, stock, price or delivery promise.
- No medical diagnosis or treatment advice. Health claims require evidence and regulatory review; refer clinical questions to the Medical Guide role.
- No autonomous publication, price changes, ad spend, order handling or customer messaging without explicit scoped approval.
- Do not scrape restricted sources or treat promotional material as independent evidence.

Pre-implementation deliverables: product/SKU schema, evidence-source register, claim-to-evidence matrix, synthetic product/customer cases, privacy/data-flow review, channel capability matrix and acceptance tests.

## Кадровик — product boundary

Stable ID: `hr-intelligence`. This is a governed contact and professional-context organizer, not a hiring decision system, covert investigator or people-scoring engine.

Capabilities to specify:
- Person and organization cards with stable internal IDs, aliases and identity-confidence state.
- Source-linked professional role/history, public achievements and business relationships.
- Interaction timeline, explicit commitments, meetings and owner follow-ups.
- Authorized connector ingestion (mail, calendar, chats, files, CRM) with per-source permissions.
- Lawful public-source research with provenance, source date and contradiction tracking.
- Nightly incremental refresh and an owner-only morning digest, when scheduler/connectors exist.
- Candidate facts enter a staging/review queue; no silent promotion of uncertain facts.
- Optional shared-memory review by all *eligible enabled* agents; unavailable/unauthorized agents are explicitly NOT_REVIEWED.

Privacy rules: data minimization; no sensitive-trait inference or hidden dossiers; no leaked/stolen data, access-control bypass or CAPTCHA evasion; no automatic hiring/firing, eligibility or risk decisions; no outbound contact or source mutation without separate approval. Each fact records source, observed/event dates, confidence, direct/inferred status and review history.

## Token — product boundary

Stable ID: `token-network`. Initial design is a centrally authoritative internal utility-credit ledger, not a cryptocurrency, investment, cash equivalent or guaranteed income.

Domains:
1. Mother-owned identity and account registry; public username is a routing alias, never the security identity.
2. Wallet read model: available/reserved balance and transaction history.
3. Immutable double-entry ledger; atomic transfers; idempotency; no overdraft; corrections only via compensating entries.
4. Explicit issuance policy, budget, reason code, recipient, approval and audit record.
5. Verified compute/work contribution settlement only after task acceptance; device online/assigned status alone earns nothing.
6. Service metering and tariffs for AI/VPN or other approved network services.
7. Payment intent and invoice flow with explicit confirmation; only authoritative SETTLED ledger state creates entitlement.
8. Time-bounded, signed capability entitlements for agent tiers; expiry disables paid capabilities without deleting user data or blocking free baseline.

Gating: no live wallet, token issuance, payments, exchange, cash redemption, external blockchain or public earning promises until legal/accounting, economic, abuse, privacy, security and operational reviews are approved. Never conflate resource measurement units (e.g. GCU) with ledger units. Clients and agents cannot mutate balances directly.

## Specialist role catalogue

Roles are responsibilities and capability sets, not model providers. GLAFIRA Core remains coordinator and policy authority. A model/provider change must not silently change role permissions.

| Role | Stable ID | Primary responsibility | Non-negotiable boundary |
|---|---|---|---|
| Врач / Medical Guide | `medical-guide` | Explain evidence, terminology, labs and prepare clinician questions | No definitive diagnosis, prescribing or medication changes; urgent symptoms go to emergency care |
| Юрист / Адвокат | `legal-advocate` | Jurisdiction-aware legal research, document review and draft correspondence | Not a licensed representative; no filings/signatures/formal actions without approval |
| Банкир / Finance | `banker` | Budgeting, cash flow, accounting support, tax calendars and financial research | No payments, trades, tax submissions or guaranteed returns |
| Пресс-секретарь | `press-secretary` | Public communications, content, FAQ, social inbox and approved publishing workflows | Default read/draft; no send/publish/ad spend without scoped authorization |
| SMM-менеджер | `smm-manager` | Channel strategy, content calendars, audience/analytics and campaign experiments | Official APIs only; no fake engagement, policy bypass or unapproved spend |
| Коммерческий директор | `commercial-director` | Sales pipeline, conversion, margin and commercial coordination | No invented prices/stock/margins; discounts and commitments require approval |
| Кадровик | `hr-intelligence` | Professional contact/organization knowledge and follow-ups | No covert surveillance, sensitive profiling or consequential employment decisions |

Do not create an «Аналитик» role: analysis is a shared capability of GLAFIRA and every specialist. New roles require a stable ID, purpose, scope, source policy, data classification, capability manifest, escalation rules, test fixtures and owner-approved release gate.

## Shared agent contract

Every specialist must have: versioned role instructions; project-scoped knowledge; evidence/provenance rules; explicit input/output schemas; capability allow-list; least-privilege source access; human approval policy; audit trail; retention/deletion behavior; synthetic/adversarial tests; backup/restore compatibility; and honest states (planned, specified, implemented, tested, enabled).

No specialist may grant itself permissions, call another agent in an uncontrolled loop, expose secrets to a model, or claim an external action succeeded without connector confirmation.

## Migration source map

This catalogue consolidates legacy documents:
- `docs/AGENT_PROJECTS/README.md`
- `docs/AGENT_PROJECTS/{BANKER,HR_INTELLIGENCE,LEGAL_ADVOCATE,MEDICAL_GUIDE,PRESS_SECRETARY}_PROJECT.md`
- `docs/SPECIALIST_ROLES.md` and `docs/SMM_SPECIALIST_ROLE.md`
- `docs/GLAFIRA_NETWORK_BUSINESS_AND_TOKEN_ECONOMY.md`
- `docs/GLAFIRA_DEVICE_TOKEN_ECONOMICS_MODEL.md`
- `docs/TOKEN/AGENT_DAILY_TARIFFS_AND_PERSONAL_UPDATES.md`
- `docs/HR_INTELLIGENCE_AGENT_TRAINING.md`

The source documents remain in the legacy repository. This file is a curated migration, not a claim that all legacy proposals were fully accepted as implementation requirements. Conflicting or commercially consequential details require a recorded owner decision before implementation.
