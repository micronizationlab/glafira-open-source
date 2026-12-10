> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Preserved research only; not an active implementation plan. See [Experimental RRS archive](../README.md) and [ADR-0006](../../../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

> **OUT OF SCOPE v0.x — RESEARCH BACKLOG.** Preserved, not deleted. Re-entry requires an owner-approved ADR and a STATUS.md update.

# WS15 Token Economy and Settlement

**Status: research backlog only — outside scope v0.x.** No implementation or commercial launch is authorized by this document.

## 1. Purpose and boundaries

WS15 is the authoritative accounting and settlement layer connecting services and network participants. It supports:
- reward credits from verified internal network work (WS14);
- payment for external services such as OSINT reports (WS13);
- other owner-approved network services;
- transparent balance history, holds, refunds, disputes and reversals.

WS13 and WS14 must not directly mutate balances. They submit authenticated, idempotent business events to WS15. The ledger alone applies postings.

## 2. Core accounting model

Evaluate an append-only double-entry ledger (or an equivalently auditable accounting model) with:
- immutable transaction IDs and idempotency keys;
- accounts and explicit asset/credit definitions;
- debit/credit postings and balance derivation;
- holds/reservations before expensive work;
- settlement only on the agreed service/task state;
- refunds, disputes, reversals and adjustments as new linked entries;
- reconciliation and tamper-evident audit history;
- per-user, per-service and system-level limits.

Do not overwrite historical transactions to "fix" balances. Correct them with linked reversal/adjustment records.

## 3. Supply, issuance and sinks

A token sink is not, by itself, an anti-inflation mechanism. Model the full supply and demand:
- issuance sources, caps, schedules and authorization;
- verified work rewards and fraud reversals;
- service consumption/burn, fees or treasury transfers;
- outstanding liabilities, reserves and unredeemed balances;
- demand, velocity, concentration, churn and service capacity;
- token purchase/redemption only if separately approved and legally supported.

Distinguish token burn (permanent supply reduction), transfer to a treasury account, and payment to a service provider. They have different economic effects and must not be described interchangeably.

The sample OSINT prices and reward logic are hypotheses, not a tariff. Price in tokens only after unit economics, service cost, abuse risk, taxes/fees, refund policy and token supply rules are modeled.

## 4. Security and operational requirements

- Authenticate service identities; authorize every posting by service, event type and scope.
- Use idempotency and replay protection; reconcile duplicate, delayed and out-of-order events.
- Separate customer balances, worker reward liabilities, treasury and system accounts.
- Prevent negative balances except where an explicitly approved credit policy permits them.
- Require holds before asynchronous work with uncertain cost; release or settle holds deterministically.
- Rate-limit issuance and transfers; monitor wash activity, self-referrals, multi-account farming, collusion and chargeback abuse.
- Keep a complete audit trail while minimizing personal data in ledger metadata.
- Protect keys, signing credentials and administrative adjustment operations.
- Provide exports, statements, dispute handling and operational reconciliation.

## 5. Legal and business gates

The legal nature of a token, consumer disclosures, custody, payments, fiat conversion, tax, AML/KYC and cross-border restrictions depend on jurisdiction and implementation. Obtain specialist legal/accounting review before selling tokens, promising redemption, transferring value between users, or marketing token yields. Do not assume calling it an internal utility token determines its legal status.

The initial product may instead use non-transferable service credits, but this is an option for owner/legal evaluation, not a preselected classification.

## 6. Acceptance evidence before implementation

- Approved token/credit classification and jurisdiction matrix.
- Issuance, sink, reserve and liability model with stress scenarios.
- Unit economics for each paid service and worker task.
- Ledger invariants and property-based/concurrency tests.
- Idempotency, replay, refund, dispute and reconciliation tests.
- Fraud and abuse model for rewards, purchases and referrals.
- Explicit owner decision recorded in ADRs.

## 7. Relational ledger schema reference

The provisional account/transaction/posting model and its invariants are specified in [WS14–WS15 Data Model and PostgreSQL Schema Proposal](../architecture/WORKFORCE_DATABASE_SCHEMA.md). The submitted single-row token_ledger sketch is retained as source material but is not adopted as the authoritative ledger: use immutable double-entry postings, per-asset balancing, idempotent source events, linked reversals and rebuildable balance projections. No token unit, transferability, issuance rule or reward amount is approved by this schema proposal.


## Cross-validation rewards and expert holds — policy boundary

Consensus and validation may generate reward/hold events, but WS14 is not a wallet or ledger writer. Every base reward, consensus bonus, expert bonus, refundable stake/hold, release, forfeiture, refund or reversal must be authorized and settled by WS15 using signed idempotent source events and immutable double-entry postings.

No numeric amount or payout formula from the cross-validation sketches is approved. Candidate amounts (including example base payments, bonuses and expert stakes) require owner approval, asset-unit definition, fraud/collusion analysis, cost and unit-economics modeling, and legal/accounting review. A refundable hold is distinct from a burn or fee; define its lifecycle, release conditions, dispute/appeal route and authority before implementation.

Do not financially penalize a participant solely for being an answer outlier. Any adjustment requires validated evidence and a policy with notice, review and appeal. Consensus confidence or vote count is not itself a financial authorization; WS15 must accept only authenticated, policy-qualified, idempotent events.


## B2B campaign budgets and reservations

B2B campaign quotes, customer charges, worker rewards, platform fees, taxes and verification costs must be separate price components. WS16 may request a WS15-authorized budget reservation; only WS15 can create held/available/settled ledger postings, charge, release, refund or reverse funds. A wallet shown in the B2B dashboard is a derived account projection.

A ledger hold/reservation is not automatically legally regulated escrow or conditional deposit. Do not market it as escrow until custody, provider, jurisdiction, licensing and legal/accounting requirements are reviewed. Fiat and crypto funding rails, token/fiat conversion, token value, reward rates and campaign pricing remain unapproved. See [WS16 B2B Campaign Platform](../products/KADROVIK_B2B_CAMPAIGNS.md).



## Owner-provided ledger operation vocabulary

The initial operation vocabulary is `purchase`, `task_reward`, `vpn_spend`, `ai_spend`, `osint_spend`, `referral_bonus`, `penalty`, `expiration` and `burn`. This vocabulary does not approve any price, reward rate, token classification or issuance policy.

### Concurrency, idempotency and immutable history

The ledger must prevent race conditions across concurrent spends and rewards. Each operation has a globally unique operation ID and scoped idempotency key; uniqueness is enforced transactionally. Validate available funds and append all balanced postings atomically under serializable isolation or an equivalent account-level lock/version-and-retry mechanism. Do not implement read-balance-then-write-balance as separate unprotected steps. Conflicting retries return the original operation result or a deterministic conflict; they never post twice. Projections are rebuilt from immutable postings. Corrections use reversal/adjustment entries, not destructive edits.

A hold/reservation, penalty, expiration and burn are distinct lifecycle events. A disputed amount must not be silently burned; a penalty requires evidence, notice, policy, review and appeal. A task reward requires a verified WS14 event; installation or heartbeat alone is not reward evidence. VPN entitlement remains separate from wallet balance and token spending is authorized only through WS15 after exact policy checks.

The schema and tests in [Contracts v1](../../contracts/v1/README.md) define the initial operation enum. Physical database engine, transaction isolation configuration and ledger accounting model require a separate ADR and concurrency test evidence.
