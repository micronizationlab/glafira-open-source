> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Historical/experimental reference only. Do not use as active roadmap, implementation assignment or acceptance requirement. Reopening requires a new owner-approved ADR after Stage 1 acceptance. See [ADR-0006](../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

# Token network — product and ledger specification

**Stable ID:** `token-network`
**Status:** research/specification only. No live wallet, issuance, payment, cash redemption or production service is authorized by this document.

## Product definition

Token is the internal utility-credit and service-accounting domain for the Русская распределённая сеть (РРС). The initial model is centrally authoritative under GLAFIRA Mother, not a cryptocurrency, investment, fiat claim, guaranteed income or external provider billing credit.

Potential utility:
- pay for approved GLAFIRA AI services and VPN access;
- transfer internal units between network members using unique usernames resolved by Mother;
- reward voluntary, verified and accepted compute/work contributions;
- reserve/spend credits for approved network services.

"Free" access through earning or receiving credits does not mean compute, electricity, bandwidth, hosting or VPN traffic have zero cost.

## Authority boundaries

Mother owns account identity, device enrollment/revocation, issuance policy, authoritative ledger and service settlement if approved. Clients may display cached balances with freshness metadata but cannot mint, settle or mutate balances. Agent nodes report task evidence; they never issue credits or write the ledger. Bridge transports authenticated versioned messages and does not grant economic authority.

## Ledger invariants

- Double-entry accounting: each transfer has equal debit and credit.
- Immutable posted journal; corrections use compensating entries with reason, actor, approval and audit.
- Atomic debit/credit in one transaction.
- Idempotency key prevents duplicate posting on retry.
- No overdraft; concurrent spending cannot reuse the same available balance.
- Explicit available, reserved, issued, spent, transferred and outstanding balances.
- Sender confirms resolved recipient and amount before transfer.
- Offline recipient synchronization does not erase a committed ledger credit.
- Issuance requires a policy version, budget, reason code, source task/approval, recipient, amount, actor/signature and timestamp.

## Contribution reward model

Reward only accepted, verified useful work. Assignment, device-online status, raw uptime or unverifiable output alone do not earn credits. Calibration must use actual device/workload benchmarks, accepted-work ratio, quality/reliability policy, energy and network costs, and budget caps. No fixed token-per-hour or token-per-CPU promise before measurement and abuse testing. Smartphone contribution is opt-in, bounded, visible and revocable; cellular data must never be silently consumed.

Keep resource measurement units (e.g. GCU) separate from ledger units. A reward formula and version must be published before use.

## Service tariffs and entitlement

AI/VPN/service tariffs are distinct SKUs. A payment intent contains invoice ID, account, product/agent, tariff, recipient, daily price, duration, total and expiry. User confirms the full breakdown. Only an authoritative SETTLED ledger state grants an entitlement. Client return screens, callbacks without ledger confirmation or screenshots of receipts do not prove payment.

Agent tier entitlements are signed, recipient-bound, time-limited capability manifests. They specify agent ID, tariff, capabilities, validity, package/version/hash and signature. Core verifies recipient, signature, hash, version, expiry and policy. Expiry disables paid capabilities but preserves user data and free baseline.

## Governance and release gates

Before public or production use, owner decisions and independent reviews must settle:
- unit precision, supply policy, issuance limits, budgets and treasury;
- service tariffs, refunds, disputes, fees and outage handling;
- device contribution limits, verification and abuse controls;
- offline/grace/revocation behavior and multi-device entitlement;
- legal, tax, accounting and consumer-protection treatment by jurisdiction;
- security, key management, backups, incident response and operational monitoring.

No external sale, cash redemption, exchange listing, external blockchain bridge, investment framing or earnings promise without separate legal/accounting approval. Default no expiry unless the owner explicitly approves and discloses a different policy.

## Legacy source

Migrated from `docs/GLAFIRA_NETWORK_BUSINESS_AND_TOKEN_ECONOMY.md`, `docs/GLAFIRA_DEVICE_TOKEN_ECONOMICS_MODEL.md` and `docs/TOKEN/AGENT_DAILY_TARIFFS_AND_PERSONAL_UPDATES.md` in `micronizationlab/glafira-ai-hub`. Full source history remains in the legacy repository.
