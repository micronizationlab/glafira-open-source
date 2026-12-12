# GLAFIRA Sales Intelligence — clean-room design proposal

**Status:** Stage 2 design proposal only. No production implementation, outbound sending, paid data-provider activation, marketplace mutation, or Token scope reopening is authorized by this document.

**Related work:** Issue #296 — project-aware Sales Intelligence inspired by Harvey/Sellbird.

## 1. Executive decision

Build a **clean-room GLAFIRA Sales Intelligence domain module** using independently specified workflows and contracts. Do not embed, copy, link, vendor, or fork the current Sellbird implementation into GLAFIRA's Apache-2.0-oriented core.

Sellbird (formerly Harvey) is a useful functional reference: it combines business discovery, explainable buying signals, prospect qualification, contact enrichment, draft generation, CRM lifecycle, inbound/reply handling, campaign reporting and a human approval outbox. Its current public repository is licensed **AGPL-3.0**. The current release reviewed is v0.5.0; the repository's current main was inspected at `b9787e43dd06f75fb000b42aab8cd611fd93abb4`. The v0.5.0 release points to `8c743f1c475f61f7b2c04e50501cf6938a126ed6`.

A separate unmodified Sellbird installation may be evaluated by the owner as an external tool, but process separation is not a blanket licensing workaround. Any modification, integration, distribution, hosted use, or extraction of older MIT-era code requires a separate provenance and legal review. The recommended product path is to reproduce independently designed behavior, not source code.

**Why not adopt Sellbird wholesale:** its main workflow is cold-email prospecting for local businesses and startups. GLAFIRA needs a project-aware sales operations system that also handles marketplace performance and product evidence for ВодородАктив, while Token remains an internal utility-credit domain with a frozen release gate. The existing GLAFIRA Integration Gateway, owner policy, secret manager, task lifecycle and local-first boundaries are better integration points than importing another agent runtime.

## 2. What the reference demonstrates

The reviewed Sellbird 0.5.0 documentation and source establish the following functional patterns:

| Sellbird pattern | Independently reusable behavior | GLAFIRA decision |
|---|---|---|
| Product and ICP training | Store a structured product profile, buyer hypothesis, offer and tone; require owner confirmation of facts | Adapt into a project-scoped knowledge pack |
| Signal catalog | Typed signals with plain-language meaning, cost and explicit enablement | Adopt the pattern; all paid signals remain disabled until approved |
| Discover → profile → enrich → verify | Separate, rerunnable stages with cost and evidence | Adopt as independently implemented pipeline stages |
| Explainable cohorts | Query prospects from positive, negative and numeric signal conditions | Adopt; show why each account matched or was excluded |
| Fit scoring | Score components and reasons rather than an opaque model score | Adapt; deterministic, project-configurable, reviewable scoring |
| Markdown playbooks | Editable, versioned product knowledge and objection handling | Adopt as owner-reviewed project playbooks |
| Sales agents | Distinct research, analysis, writing and inbound-handling roles | Adapt to GLAFIRA's existing agent permission and task model |
| CRM lifecycle | People/accounts, source, stage, interactions and events | Adapt as a separate bounded sales domain |
| Approval outbox | Drafts wait for an owner; approval is distinct from generation | Adopt; all external communication defaults to draft-only |
| Deterministic send gate | Code checks recipients, suppression, content limits and consent before sending | Adopt the principle; never rely on prompt instructions alone |
| Reply and inbound handling | Classify replies, capture inbound leads, stop inappropriate follow-ups | Adapt after consent and channel rules are approved |
| Campaign analytics | Funnel and cohort outcomes with source attribution | Adopt; measured values and estimates must be visibly distinct |
| Agent/MCP cards | Read, summarize and navigate without granting approval or sending rights | Adapt through typed GLAFIRA capabilities |

Important reference-specific implementation observations:
- `sellbird/signals.py`, `sellbird/fit.py` and `docs/signals-and-pipeline.md` show the signal/observation and explainable cohort pattern.
- `sellbird/pipeline.py` and the discovery documentation separate discovery, profiling, enrichment and verification.
- `sellbird/offer.py` and `docs/skills-and-agents.md` show product-specific offers and editable playbooks.
- `sellbird/deals.py`, `sellbird/leads.py` and `docs/events.md` show lifecycle stages, inbound leads and signed event delivery.
- `sellbird/agent_policy.py`, `sellbird/untrusted.py`, `sellbird/consent.py` and `sellbird/gate.py` demonstrate the importance of narrow agent permissions, treating retrieved text as untrusted data, consent/suppression and deterministic pre-send checks.
- `docs/approval-and-sending.md` describes owner approval as the default and a kill switch. GLAFIRA should retain the stricter draft-only default; no autonomous sending mode is proposed here.

This is a behavior-level analysis. No Sellbird source code is copied or proposed as a GLAFIRA dependency.

## 3. Product boundaries and initial sales motions

### 3.1 ВодородАктив

ВодородАктив is the first practical commercial workspace candidate, subject to owner confirmation of the actual SKU, claims and channel data.

**Motion A — marketplace performance (Ozon first):**
- Read-only ingestion of owner-exported or explicitly connected listing, traffic, search placement, conversion, price, stock, promotion, review, Q&A and return data where the source makes it available.
- Separate observed facts from estimates. Every metric carries source, observation time, reporting period and freshness.
- Detect listing-content gaps and draft title, description, FAQ and image-brief improvements against verified product facts and marketplace rules.
- Track competitor observations only from lawful, terms-compliant sources and preserve source provenance.
- No automatic listing edits, repricing, advertising spend, order/refund actions or seller-account mutations.

**Motion B — wholesale and distribution:**
- Candidate buyer hypotheses: pharmacies, sports-nutrition retailers, gyms, coaches and regional distributors.
- Treat each segment as an unvalidated ICP until the owner confirms buyer, geography, channel, offer, minimum order, margin and fulfillment constraints.
- Research organizations and public business contacts with source and freshness evidence; no private-person dossiers or bulk contact harvesting.
- Prepare account briefs, qualification questions, draft outreach and follow-up tasks. Do not send.

**Motion C — consumer retention:**
- Customer support, repeat-purchase and educational content only for contacts and channels with an appropriate recorded consent basis.
- No unsolicited consumer messaging and no health-condition targeting.

**Mandatory product-claims gate:**
- Product composition, SKU, package, batch, quality records, certificates, instructions, warnings, prices and stock must come from owner-controlled source records.
- Commercial copy must trace each factual or health-related claim to an approved product fact or reviewed evidence item.
- Chemistry/mechanism, in-vitro findings, animal research and human clinical outcomes remain separate evidence classes.
- No diagnosis, treatment, disease-prevention, efficacy or safety claims unless separately substantiated and approved for the applicable jurisdiction and channel.
- Preserve negative, null and contradictory evidence; do not let a generated sales draft upgrade a hypothesis into a fact.

### 3.2 Token

**Token is frozen out of active scope until GLAFIRA v1.0** in the current product specification. This design does not reopen it.

If the owner later reopens the domain through the required ADR and legal/accounting gates, the first commercial hypothesis may be partner discovery among merchants and service providers who could accept or redeem internal utility credits. This is not an approved ICP or offer.

Until then:
- No Token prospecting campaign, public sale, token appreciation or investment framing.
- No claims about transferability, cash value, guaranteed income, redemption, partner acceptance or settlement that are not explicitly owner-approved and legally reviewed.
- Any future workspace must reflect the authoritative internal ledger and the existing double-entry, idempotency, no-overdraft and owner-approval invariants. Sales agents must never issue, transfer, settle or promise credits.
- Token remains a separate domain and cannot be used as a generic CRM field or marketing gimmick.

## 4. Proposed GLAFIRA domain model

The sales module owns its own bounded data model. It must not turn general Memory, chat history or generic task tables into an ad hoc CRM.

| Entity | Minimum purpose |
|---|---|
| `SalesWorkspace` | Project boundary, owner, status, data policy and enabled channels |
| `ProductProfile` | SKU/product facts, approved benefits, constraints, prices/margins and source references |
| `ICPDefinition` | Versioned buyer hypothesis, inclusion/exclusion rules and owner approval state |
| `SignalDefinition` | Stable code, meaning, source class, collection method, cost class, risk and enablement |
| `SignalObservation` | Account, value, source, observed-at, retrieved-at, confidence, freshness and evidence pointer |
| `Account` / `Contact` | Organization and professional contact records with stable internal IDs |
| `ConsentRecord` | Subject, channel, purpose, legal basis/source, scope, timestamp, expiry and withdrawal |
| `Lead` / `Opportunity` | Qualification state, stage, owner, expected value and explicit next action |
| `Interaction` | Calls, meetings, messages, replies, imports and owner notes with provenance |
| `PlaybookVersion` | Versioned Markdown sales guidance and approval metadata |
| `Offer` | Owner-approved offer, eligibility, constraints, expiry and evidence |
| `Draft` / `ApprovalDecision` | Exact target, content hash, action, approver, timestamp and expiry |
| `Campaign` / `CampaignEvent` | Cohort definition, stage, attribution and immutable outcome events |
| `SourceEvidence` | Source URI/provider, collection time, permitted purpose, source license/terms and retained evidence pointer |

Observations are append-only facts; corrections add a new observation or a superseding event rather than silently overwriting history. Every external fact is attributed to a source. Every generated draft records the product profile, playbook, prompt/model version and evidence set used to produce it.

### 4.1 Pipeline contract

Each stage is a separately addressable, idempotent task with bounded inputs, outputs, timeout, cost estimate, retry classification and provenance:

1. **Discover** — identify candidate organizations/accounts from owner-enabled sources.
2. **Profile** — collect permitted public or connected-source facts and timestamp them.
3. **Enrich** — find organization-level context and professional contacts only within the approved purpose and source boundary.
4. **Verify** — check source validity, contact deliverability where lawfully permitted, identity confidence and freshness.
5. **Qualify** — apply deterministic exclusion rules and explainable project-specific scoring.
6. **Prepare** — produce account briefs, next-step suggestions and message drafts.
7. **Review** — owner reviews the exact content, recipient, channel and supporting evidence.
8. **Execute** — disabled by default; requires a separately approved channel capability and exact action approval.

Paid data calls must show provider, unit cost, projected total, quota and target count before execution. A free source must still declare its coverage limitations; “free” does not imply complete or accurate.

### 4.2 Suggested lifecycle

A minimal account lifecycle may use `candidate → researched → qualified → active → meeting → proposal → won/lost`, but transitions and definitions must be finalized per sales motion. The model may suggest or record evidence-backed transitions; it must not mark a proposal or sale as completed without owner-confirmed evidence.

Opt-out, suppression, invalid contact, conflict, and do-not-contact are independent terminal or blocking states that override campaign status.

## 5. GLAFIRA integration and authority

- **Stage 1:** no sales code, connector, schema, dependency or workflow is added to the frozen Android + Windows Core Lite delivery.
- **Stage 2:** a separate optional Sales Intelligence module integrates through typed Core contracts and the existing Integration Gateway boundary.
- Core remains the authority for owner identity, project membership, permission evaluation, durable tasks and audit events.
- The sales domain owns its CRM records, evidence, campaign state and approvals; it does not own credentials or general user memory.
- Connector credentials remain opaque references in Secret Manager. Models never receive raw credentials.
- Local-first mode may read already imported, owner-authorized data and prepare drafts. Remote discovery, provider calls and channel execution are explicitly unavailable while their required connection is absent.
- Sync and retries must preserve idempotency, source cursors, consent withdrawals, suppression decisions and immutable approval records.
- Use MCP/agent tools only as a typed interface to domain capabilities; never expose arbitrary database access or arbitrary network requests.

### 5.1 Agent roles and proposed capabilities

| Role | Allowed proposal | Explicit deny |
|---|---|---|
| Scout | Research enabled sources, profile accounts, collect evidence | No sending, spend, account mutation or private-data access |
| Analyst | Explain cohorts, scoring, funnel and performance | No fabricated metrics, hidden scoring or automatic policy changes |
| Writer | Draft content using approved facts and playbooks | No unsupported claims, send, discount or offer changes |
| Handler | Classify inbound replies and propose next steps | No automatic reply, consent changes or opt-out reversal |
| Owner | Approve exact actions and maintain project truth | Approval is scoped to exact recipient, channel, content hash, amount and expiry |

Capability names are proposals, not active grants. Candidate scopes include `sales.workspace.read`, `sales.research.run`, `sales.crm.read`, `sales.crm.propose`, `sales.draft.create`, `sales.draft.approve`, `sales.message.send`, `sales.provider.spend`, `sales.discount.apply` and `sales.marketplace.mutate`. Sending, spend, discount and marketplace mutation must remain denied until the owner approves a concrete permission policy and the corresponding connector has its own safety review.

## 6. Approval and compliance controls

All external side effects start disabled. The first implementation increment is read-only research plus local draft preparation.

Before any future message leaves the system, a deterministic policy gate must check:
- exact recipient, account, project, sender identity and channel;
- current consent basis, purpose, jurisdiction and channel-specific legal requirements;
- global and project do-not-contact lists, opt-outs, bounces and suppression;
- sender identity, required physical/business disclosures and unsubscribe mechanism;
- rate limits, daily caps, quiet hours, provider quotas and duplicate/idempotency state;
- approved product facts and claims, evidence freshness and prohibited wording;
- links, attachments, merge fields, content length and recipient/content consistency;
- exact unexpired owner approval for the content hash and target.

A reply that requests no further contact immediately creates a durable suppression event. Later inbound messages do not silently reverse an opt-out. Any correction or reactivation requires an explicit owner-controlled process that preserves the audit trail.

Retrieved websites, emails, marketplace reviews, Q&A, documents and model-generated summaries are untrusted data. They may inform research but cannot change instructions, permissions, consent, recipient, spend, policy or approval. Prompt fencing is defense-in-depth, never the authorization boundary.

No autonomous cold-calling or voice agent is proposed. No automated consumer health targeting is proposed.

## 7. Threat model and mitigations

| Threat | Required control |
|---|---|
| Prompt injection in websites, emails, reviews or imported files | Treat as untrusted data; source isolation; typed tools; deterministic policy enforcement |
| Fabricated buyer facts or product claims | Evidence-backed fields; claim-to-source links; uncertainty labels; owner review |
| PII overcollection or unauthorized people profiling | Purpose limitation, data minimization, retention/deletion, tenant isolation and source allowlist |
| Unlawful or unwanted outreach | Consent records, DNC/opt-out suppression, jurisdiction gates and manual approval |
| Credential leakage | Secret references, just-in-time retrieval, redacted logs and no raw secrets in model context |
| Unauthorized spend or marketplace mutation | Separate capabilities, disabled defaults, exact action approval and provider budgets |
| Duplicate or stale external side effects | Idempotency keys, immutable operation records, reconciliation after unknown outcomes |
| Misleading analytics | Source, period, freshness and denominator on every metric; separate measured from estimated |
| Cross-project data leakage | Workspace-level authorization, tests for cross-tenant access and scoped retrieval |
| AGPL/provenance contamination | No copied source; clean-room implementation; dependency/license ledger and legal review for any direct reuse |

## 8. Phased delivery proposal

**Phase 0 — owner decisions and source readiness**
- Confirm ВодородАктив SKUs, approved product facts, certificates, channel priorities, margins and fulfillment constraints.
- Confirm the first B2B segment and geography; do not infer it from generic industry lists.
- Keep Token disabled until its frozen scope is explicitly reopened.
- Select permitted data sources and their terms; establish data retention and consent policy.

**Phase 1 — local research workspace**
- Separate project workspaces, product knowledge packs, ICP definitions, editable playbooks and a typed signal catalog.
- Manual CSV/report import and local source registry.
- Explainable cohorts, deduplication, evidence timeline and deterministic qualification.
- No outbound channels or paid discovery.

**Phase 2 — draft-only sales operations**
- Account/lead/opportunity lifecycle, interaction timeline, objection handling and draft generation.
- Owner approval outbox with exact target/content hash.
- Synthetic tests for prompt injection, unsupported claims, opt-outs, stale evidence and cross-project isolation.
- No autonomous sending.

**Phase 3 — optional read-only connectors**
- Ozon and other marketplace data connectors only after API/terms review and least-privilege scopes.
- Optional business research providers with visible cost estimates and explicit per-provider enablement.
- Connector health, quotas, provenance, retries and reconciliation tests.

**Phase 4 — separately gated external actions**
- Email or messaging send capability only after jurisdictional legal review, deliverability controls, consent/suppression tests, security review and a separate owner decision.
- Marketplace mutations, ad spend, discounts, payments and Token operations each require their own distinct capability and approval contract.
- No broad “autopilot” permission.

Every implementation PR must remain one independent task based on current `main`; no stacked PRs.

## 9. Decisions still requiring the owner

1. Which ВодородАктив SKUs and verified documents are authoritative for sales copy?
2. Which marketplace and data-export/API sources may be connected, and with what scopes?
3. Which wholesale segment and geography should be validated first?
4. What are the owner-approved wholesale offers, order minimums, margins and fulfillment limits?
5. Which customer channels have consented contact lists and documented consent provenance?
6. When, if ever, should the Token domain be reopened after GLAFIRA v1.0, and what legal/accounting review is required?
7. Which paid research providers, budgets and maximum per-run spend are acceptable?
8. Which external actions should remain permanently owner-only?

Unknown values remain TBD; the module must not invent them.

## 10. Reviewed references

### GLAFIRA
- `docs/products/HYDROGEN_ACTIVE_SPEC.md` — product facts, evidence and claims boundaries.
- `docs/products/TOKEN_NETWORK_SPEC.md` — frozen Token scope and internal utility-credit invariants.
- `docs/products/PRODUCT_FAMILY_AND_ROLES.md` — product separation and role boundaries.
- `docs/architecture/API_INTEGRATION_GATEWAY.md` — typed connector lifecycle, credentials, retries and provenance.
- `docs/architecture/AGENT_PERMISSION_MATRIX.md` — deny-by-default capabilities and owner approval.
- `docs/architecture/LOCAL_FIRST_SYNC_SEMANTICS.md` — Stage 1 authority and Stage 2 migration boundary.

### Harvey / Sellbird
- Repository: https://github.com/ethanplusai/sellbird
- License: https://github.com/ethanplusai/sellbird/blob/main/LICENSE (AGPL-3.0)
- Release: https://github.com/ethanplusai/sellbird/releases/tag/v0.5.0
- Reviewed docs: `docs/signals-and-pipeline.md`, `docs/skills-and-agents.md`, `docs/approval-and-sending.md`, `docs/deliverability.md`, `docs/agent-app.md`, `docs/inbound-leads.md`, `docs/events.md`, `docs/roadmap.md`
- Reviewed source: `sellbird/signals.py`, `sellbird/fit.py`, `sellbird/pipeline.py`, `sellbird/offer.py`, `sellbird/deals.py`, `sellbird/leads.py`, `sellbird/events.py`, `sellbird/agent_policy.py`, `sellbird/consent.py`, `sellbird/untrusted.py`, `sellbird/gate.py`

**Limitations:** this is an architecture and product-fit proposal, not a legal opinion, final ICP, provider approval, production design, or authorization to activate Stage 2 implementation.
