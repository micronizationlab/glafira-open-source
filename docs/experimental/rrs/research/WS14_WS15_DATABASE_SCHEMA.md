> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Preserved research only; not an active implementation plan. See [Experimental RRS archive](../README.md) and [ADR-0006](../../../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

> **OUT OF SCOPE v0.x — RESEARCH BACKLOG.** Preserved, not deleted. Re-entry requires an owner-approved ADR and a STATUS.md update.

# WS14–WS15 Workforce and Ledger Data Model

**Status: research backlog only — outside scope v0.x.** No implementation or commercial launch is authorized by this document.

## 1. Design invariants

1. Users are account owners; devices are separately enrolled, revocable worker nodes. User-level reputation is not device Trust Score evidence.
2. Hardware-derived fingerprints (MAC, CPU/serial, OS fingerprint) are not identity. Use an opaque enrollment ID bound to a public key; support key rotation and revocation.
3. Worker-visible task payloads never contain honey-pot answers, expected outputs or validator-only ground truth.
4. Tasks support multiple assignment attempts. Retry, cancellation, expiry and reassignment preserve history.
5. Verification is separate so multiple independent validators, disagreement, re-review and appeals can be represented. A worker cannot verify its own result.
6. WS14 emits an authenticated, signed, idempotent reward event only after verification policy passes. WS14 never writes balances or ledger postings.
7. WS15 is the sole financial source of truth: immutable transactions and double-entry postings. A displayed balance is a derived projection.
8. Trust Score, XP/level, device capability, task difficulty and token accounting are distinct concepts.
9. Use UTC timestamps (timestamptz), explicit lifecycle states, bounded JSON schemas and schema versions. Store large outputs in protected object storage with content digests.
10. Foreign-key deletion must preserve financial, audit, verification and dispute history. Prefer revocation/deactivation over cascading deletion.

## 2. Entity relationships

- One user may own multiple enrolled devices.
- One task may have multiple assignment attempts.
- One assignment may have multiple independent verification records.
- Verified completion may emit a WS15 business event, but that event can settle only once.
- User-visible balances derive from WS15 postings, not from incrementing a field on users.

## 3. Illustrative PostgreSQL DDL

This is a schema-review starting point, not a production migration. It omits deployment-specific row-level security, cryptographic key management, deferred accounting triggers and full operational indexing.

### 3.1 Users

~~~sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    telegram_id VARCHAR(50) UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'SUSPENDED', 'CLOSED')),
    global_trust_score SMALLINT NOT NULL DEFAULT 50
        CHECK (global_trust_score BETWEEN 0 AND 100),
    total_xp BIGINT NOT NULL DEFAULT 0 CHECK (total_xp >= 0)
);
CREATE INDEX idx_users_telegram ON users(telegram_id)
    WHERE telegram_id IS NOT NULL;
~~~

The submitted token_balance field is removed: it is not an independent source of truth. global_trust_score is a derived user summary, not a device score or authoritative event history. XP totals and career levels derive from append-only progression events; cached totals are optional. Telegram identity must be verified before binding and safely re-bindable through an audited flow.

### 3.2 Devices

~~~sql
CREATE TABLE devices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    enrollment_key_fingerprint BYTEA NOT NULL UNIQUE,
    device_type VARCHAR(20) NOT NULL
        CHECK (device_type IN ('PHONE', 'DESKTOP', 'VPS', 'OTHER')),
    capabilities JSONB NOT NULL DEFAULT '{}'::jsonb,
    capabilities_schema_version INTEGER NOT NULL DEFAULT 1
        CHECK (capabilities_schema_version > 0),
    network_class VARCHAR(20)
        CHECK (network_class IN ('WIFI', 'ETHERNET', 'CELLULAR', 'OTHER', 'UNKNOWN')),
    device_trust_score SMALLINT NOT NULL DEFAULT 50
        CHECK (device_trust_score BETWEEN 0 AND 100),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'ONLINE', 'OFFLINE', 'PAUSED', 'REVOKED')),
    consented_at TIMESTAMPTZ,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_heartbeat_at TIMESTAMPTZ,
    agent_version VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_devices_status_score ON devices(status, device_trust_score DESC);
CREATE INDEX idx_devices_user_status ON devices(user_id, status);
~~~

enrollment_key_fingerprint is an opaque enrollment identity/public-key fingerprint, not a hardware fingerprint. Do not store raw MAC addresses, serial numbers, persistent precise location or unrelated installed-app inventories as identity signals. capabilities is a typed, versioned resource profile, not an unrestricted hardware dump. Device Trust Score is a cached projection backed by versioned append-only events.

### 3.3 Tasks and protected validation material

~~~sql
CREATE TABLE tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_type VARCHAR(50) NOT NULL,
    task_schema_version INTEGER NOT NULL CHECK (task_schema_version > 0),
    difficulty_level SMALLINT NOT NULL DEFAULT 1
        CHECK (difficulty_level BETWEEN 1 AND 10),
    min_trust_score SMALLINT CHECK (min_trust_score BETWEEN 0 AND 100),
    payload JSONB NOT NULL,
    payload_schema_version INTEGER NOT NULL DEFAULT 1
        CHECK (payload_schema_version > 0),
    required_capabilities JSONB NOT NULL DEFAULT '{}'::jsonb,
    resource_limits JSONB NOT NULL DEFAULT '{}'::jsonb,
    reward_policy_id VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'AVAILABLE', 'ASSIGNED', 'VERIFYING',
                          'VERIFIED', 'DISPUTED', 'CANCELLED', 'EXPIRED')),
    is_control_task BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    available_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    CHECK (expires_at IS NULL OR available_at IS NULL OR expires_at > available_at)
);
CREATE INDEX idx_tasks_available_difficulty
    ON tasks(difficulty_level, created_at) WHERE status = 'AVAILABLE';

CREATE TABLE task_validation_material (
    task_id UUID PRIMARY KEY REFERENCES tasks(id) ON DELETE RESTRICT,
    validation_payload JSONB NOT NULL,
    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
    access_policy_id VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

difficulty_level describes complexity; min_trust_score is a separate eligibility threshold. reward_policy_id refers to a WS15-approved policy, not a worker-editable reward amount. Access to task_validation_material is restricted to the validation service and explicitly authorized operators.

### 3.4 Assignments and independent verification

~~~sql
CREATE TABLE task_assignments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE RESTRICT,
    device_id UUID NOT NULL REFERENCES devices(id) ON DELETE RESTRICT,
    attempt_number INTEGER NOT NULL CHECK (attempt_number > 0),
    status VARCHAR(20) NOT NULL DEFAULT 'OFFERED'
        CHECK (status IN ('OFFERED', 'ACCEPTED', 'EXECUTING', 'SUBMITTED',
                          'VERIFYING', 'VERIFIED', 'REJECTED', 'DISPUTED',
                          'CANCELLED', 'EXPIRED')),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    accepted_at TIMESTAMPTZ,
    started_at TIMESTAMPTZ,
    submitted_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    execution_time_ms BIGINT CHECK (execution_time_ms IS NULL OR execution_time_ms >= 0),
    result_payload JSONB,
    result_schema_version INTEGER,
    result_digest BYTEA,
    result_object_ref TEXT,
    UNIQUE (task_id, attempt_number)
);
CREATE INDEX idx_assignments_status_time ON task_assignments(status, assigned_at);
CREATE INDEX idx_assignments_device_time ON task_assignments(device_id, assigned_at DESC);

CREATE TABLE task_verifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id UUID NOT NULL REFERENCES task_assignments(id) ON DELETE RESTRICT,
    verifier_device_id UUID REFERENCES devices(id) ON DELETE RESTRICT,
    verification_method VARCHAR(30) NOT NULL,
    outcome VARCHAR(20) NOT NULL
        CHECK (outcome IN ('PASS', 'FAIL', 'INCONCLUSIVE', 'CONFLICT')),
    evidence_ref TEXT,
    policy_version VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Enforce verifier-not-worker and independence rules transactionally in the service or a database trigger; a normal CHECK cannot compare another table. Define multi-validator independence, repeat-pair limits, collusion detection and human re-review. execution_time_ms is one signal, never proof of fraud or correctness. Large results belong in access-controlled storage with a digest, schema version and opaque reference.

### 3.5 WS15 double-entry ledger

The submitted single-row token_ledger(amount, balance_after) sketch is not sufficient as the authoritative ledger. A signed amount and mutable running balance make concurrent updates, reconciliation and audit correction fragile. Use accounts, immutable transactions and debit/credit postings:

~~~sql
CREATE TABLE ledger_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_user_id UUID REFERENCES users(id) ON DELETE RESTRICT,
    account_code VARCHAR(80) NOT NULL UNIQUE,
    asset_code VARCHAR(30) NOT NULL,
    account_type VARCHAR(30) NOT NULL
        CHECK (account_type IN ('USER_AVAILABLE', 'USER_HELD', 'REWARD_PAYABLE',
                                'TREASURY', 'ISSUANCE', 'BURN', 'CLEARING')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ledger_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    idempotency_key VARCHAR(200) NOT NULL UNIQUE,
    source_service VARCHAR(50) NOT NULL,
    source_event_id VARCHAR(200) NOT NULL,
    reason VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'POSTED'
        CHECK (status IN ('PENDING', 'POSTED', 'REVERSED')),
    reverses_transaction_id UUID REFERENCES ledger_transactions(id) ON DELETE RESTRICT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_service, source_event_id)
);

CREATE TABLE ledger_postings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES ledger_transactions(id) ON DELETE RESTRICT,
    account_id UUID NOT NULL REFERENCES ledger_accounts(id) ON DELETE RESTRICT,
    side VARCHAR(6) NOT NULL CHECK (side IN ('DEBIT', 'CREDIT')),
    amount_units BIGINT NOT NULL CHECK (amount_units > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_ledger_postings_account_time
    ON ledger_postings(account_id, created_at DESC);
CREATE INDEX idx_ledger_transactions_reason_time
    ON ledger_transactions(reason, created_at DESC);
~~~

Amounts are integer smallest units of a defined asset; scale and asset semantics require approval. Every posted transaction must balance debits and credits per asset. Enforce this atomically with a deferred constraint trigger or trusted posting procedure plus database permissions; a row-level CHECK is insufficient. Posted transactions/postings are append-only. Correct mistakes with linked reversal/adjustment transactions, never UPDATE/DELETE. Idempotency keys and unique source-event references prevent duplicate settlement. Holds, releases, settlements, refunds and disputes are explicit linked account movements.

Balances are derived from postings. A materialized balance projection may be added for performance only if it can be rebuilt and reconciled; it is not authoritative. balance_after may appear in a non-authoritative statement projection, never as the accounting source of truth.

## 4. Additional event records required

The five submitted tables are a useful starting point, not a complete audit model. Define append-only records/contracts for:
- device Trust Score events: dimension, evidence, confidence, reason, policy version, timestamp and appeal state;
- user XP/progression events: source event, XP, policy version and reversals;
- task lifecycle events: actor, previous/new state, timestamp, reason and correlation ID;
- reward outbox events: signed WS14 event, stable ID, idempotency key, retry/delivery state and WS15 acknowledgement;
- ledger dispute/reconciliation events and account holds;
- Telegram identity verification/rebinding audit.

These may be tables, event-store records or equivalent durable records; physical implementation remains open.

## 5. Concurrency, indexing and retention

- Add indexes only for measured query patterns; validate JSONB indexes with realistic query plans.
- Use transaction-safe posting logic for concurrent settlement; never perform an unprotected read-modify-write balance update.
- Define uniqueness/idempotency scopes for offers, assignment attempts, verification votes and reward events.
- Define separate retention for heartbeat state, task payloads/results, security evidence, user identity and financial records.
- Define tenant isolation, row-level access, encryption/key rotation, backup/restore and migration rollback/forward before production.

## 6. Acceptance tests

- Concurrent duplicate reward requests settle once only.
- Every posted transaction balances per asset; projections reconcile to postings.
- Reversals preserve and link to original transactions.
- Workers cannot read validator ground truth or other workers' private results.
- Workers cannot verify their own assignments; validator independence/collusion rules are tested.
- Retries/timeouts/cancellations preserve prior assignment history.
- Device revocation stops new offers and invalidates credentials without deleting audit/financial history.
- Trust Score and XP projections rebuild from event history and policy versions.
- Migrations, indexes, retention, backup and restore are tested against realistic volumes.

## 7. Open owner decisions

No answers are implied. The owner must decide enrollment/identity, supported node types, retention, validator independence, database/deployment choice, initial credit/token model and legal/accounting constraints. See the [Owner Decision Queue](../architecture/OWNER_DECISION_QUEUE.md).

## 8. Related architecture

- [WS14 Internal Kadrovik / Network Workforce Orchestrator](../architecture/NETWORK_WORKFORCE_ORCHESTRATOR.md)
- [WS15 Token Economy and Settlement](../economy/TOKEN_ECONOMY.md)
- [Repository Layout Proposal](../architecture/REPOSITORY_LAYOUT.md)


## 3.6 Consensus rounds and immutable votes (proposal)

Consensus is a durable, versioned decision record for one task and one verification round. It supplements `task_verifications`; it does not replace assignment history or protected validation ground truth. A task may have multiple consensus rounds, including re-runs and arbitration, without overwriting earlier outcomes.

```sql
CREATE TABLE task_consensus (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id UUID NOT NULL REFERENCES tasks(id) ON DELETE RESTRICT,
    round_number INTEGER NOT NULL CHECK (round_number > 0),
    previous_consensus_id UUID REFERENCES task_consensus(id) ON DELETE RESTRICT,
    consensus_answer JSONB,
    consensus_answer_digest BYTEA,
    confidence_level NUMERIC(4,3)
        CHECK (confidence_level IS NULL OR confidence_level BETWEEN 0 AND 1),
    consensus_type VARCHAR(20) NOT NULL
        CHECK (consensus_type IN ('MAJORITY', 'WEIGHTED', 'EXPERT')),
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'RESOLVED', 'AMBIGUOUS',
                          'ARBITRATION', 'REVIEW_REQUIRED', 'CANCELLED')),
    policy_version VARCHAR(100) NOT NULL,
    participant_count INTEGER NOT NULL DEFAULT 0 CHECK (participant_count >= 0),
    resolved_by_type VARCHAR(30)
        CHECK (resolved_by_type IS NULL OR resolved_by_type IN
               ('CONSENSUS_POLICY', 'EXPERT', 'HUMAN', 'ASSISTIVE_MODEL')),
    resolution_evidence_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ,
    UNIQUE (task_id, round_number),
    CHECK ((status = 'RESOLVED' AND resolved_at IS NOT NULL)
        OR status <> 'RESOLVED')
);

CREATE TABLE task_consensus_votes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    consensus_id UUID NOT NULL REFERENCES task_consensus(id) ON DELETE RESTRICT,
    assignment_id UUID NOT NULL REFERENCES task_assignments(id) ON DELETE RESTRICT,
    voter_device_id UUID NOT NULL REFERENCES devices(id) ON DELETE RESTRICT,
    normalized_answer JSONB,
    answer_digest BYTEA,
    vote_weight NUMERIC(8,4) CHECK (vote_weight IS NULL OR vote_weight >= 0),
    trust_score_snapshot SMALLINT
        CHECK (trust_score_snapshot IS NULL OR trust_score_snapshot BETWEEN 0 AND 100),
    voter_role VARCHAR(20) NOT NULL DEFAULT 'WORKER'
        CHECK (voter_role IN ('WORKER', 'SPECIALIST', 'EXPERT', 'HUMAN_REVIEWER')),
    vote_outcome VARCHAR(20) NOT NULL DEFAULT 'SUBMITTED'
        CHECK (vote_outcome IN ('SUBMITTED', 'ACCEPTED', 'OUTLIER',
                                'ABSTAINED', 'INVALIDATED')),
    independence_group_ref TEXT,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (consensus_id, assignment_id),
    UNIQUE (consensus_id, voter_device_id)
);

CREATE INDEX idx_task_consensus_task_round
    ON task_consensus(task_id, round_number DESC);
CREATE INDEX idx_task_consensus_status_created
    ON task_consensus(status, created_at);
CREATE INDEX idx_consensus_votes_voter_time
    ON task_consensus_votes(voter_device_id, submitted_at DESC);
```

Implementation constraints:
- `task_consensus` records one immutable round outcome and its policy version. Do not update a resolved answer to conceal disagreement; create a subsequent round or append an adjudication record.
- `task_consensus_votes` records each participant separately. The JSON `votes` object from the initial sketch is deliberately not the authoritative vote store: relational rows support uniqueness, audit, independence checks and queryable evidence. The final normalized answer may be retained only where data classification permits; otherwise store a digest and protected object reference.
- Enforce that each vote's assignment belongs to the same task as the consensus and that the assignment's device matches the voter device in a trusted transaction/service or database trigger. A plain row CHECK cannot enforce cross-table invariants.
- A device may vote only once per round. Independence checks must also consider shared operator/account, repeated pairings, timing, referral/collusion signals and task-specific conflicts; distinct device IDs alone do not prove independence.
- `vote_weight` and `trust_score_snapshot` are evidence snapshots, not permission to let Trust Score dominate correctness. The policy must be versioned, calibrated per task class, uncertainty-aware and guarded against correlated errors and high-score lock-in.
- `confidence_level` is a calibrated policy output, not an empirical probability unless validated against representative labeled data. A 2-of-3 majority does not by itself establish 95% accuracy.
- A disagreement, outlier vote or unusually fast response is not proof of misconduct. Preserve a good-faith base reward where policy allows; apply Trust Score changes only after independent evidence and review. Fast responses are anomaly signals for corroboration, not automatic rejection.
- Expert stakes/holds, releases, bonuses, penalties and refunds are WS15 ledger operations only. WS14 may publish signed idempotent settlement events; it never changes balances. A hold is not a burn and needs explicit release/forfeit/appeal policy.
- Expert review, human moderation and assistive-model analysis are distinct outcomes. A local/remote LLM may summarize evidence or suggest a rewording, but is not an authoritative arbiter until a separately validated policy explicitly permits it.
- Do not automatically lower task difficulty or rewrite a task after disagreement. First inspect ambiguity, schema/prompt quality, source data and validator independence; any revised task is a new version/round with provenance.
- No fixed 80% majority-vote task share, 5-token base reward, consensus bonus, expert stake, or B2B accuracy guarantee is approved. These are configurable experiment candidates subject to owner approval, WS15 unit economics, legal review and empirical calibration.


## 3.7 B2B tenants, campaigns and webhook outbox (proposal)

The following logical tables support the WS16 campaign contract. They are illustrative and do not select PostgreSQL or authorize production migrations. Tenant identity and billing accounts remain separate from worker users/devices. WS15 remains authoritative for all financial balances and postings.

```sql
CREATE TABLE b2b_tenants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    legal_name TEXT NOT NULL,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (verification_status IN ('PENDING', 'VERIFIED', 'REJECTED',
                                       'SUSPENDED', 'CLOSED')),
    verification_policy_version VARCHAR(100) NOT NULL,
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE b2b_campaigns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES b2b_tenants(id) ON DELETE RESTRICT,
    external_id VARCHAR(200),
    name VARCHAR(200) NOT NULL,
    task_type VARCHAR(50) NOT NULL,
    validation_level VARCHAR(30) NOT NULL
        CHECK (validation_level IN ('STANDARD', 'CROSS_CHECK_3', 'EXPERT')),
    validation_policy_version VARCHAR(100) NOT NULL,
    input_schema_version INTEGER NOT NULL CHECK (input_schema_version > 0),
    payload_template JSONB NOT NULL,
    reward_policy_id VARCHAR(100) NOT NULL,
    quote_id VARCHAR(200),
    budget_asset_code VARCHAR(30),
    budget_cap_units BIGINT CHECK (budget_cap_units IS NULL OR budget_cap_units >= 0),
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'QUOTED', 'RESERVED', 'QUEUED',
                          'RUNNING', 'PAUSED', 'COMPLETED', 'CANCELLED',
                          'FAILED', 'DISPUTED')),
    idempotency_key VARCHAR(200) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    activated_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (tenant_id, external_id)
);

CREATE TABLE b2b_webhook_outbox (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL REFERENCES b2b_tenants(id) ON DELETE RESTRICT,
    campaign_id UUID REFERENCES b2b_campaigns(id) ON DELETE RESTRICT,
    event_id UUID NOT NULL UNIQUE,
    event_type VARCHAR(100) NOT NULL,
    schema_version INTEGER NOT NULL CHECK (schema_version > 0),
    payload JSONB NOT NULL,
    payload_digest BYTEA NOT NULL,
    delivery_status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (delivery_status IN ('PENDING', 'DELIVERING', 'DELIVERED',
                                   'RETRY', 'DEAD_LETTER', 'CANCELLED')),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    next_attempt_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ,
    last_error_code VARCHAR(100)
);

CREATE INDEX idx_b2b_campaigns_tenant_status
    ON b2b_campaigns(tenant_id, status, created_at DESC);
CREATE INDEX idx_b2b_webhook_delivery
    ON b2b_webhook_outbox(delivery_status, next_attempt_at);
```

Implementation constraints:
- Tenant verification status is not a substitute for scoped API-key authentication, representative authorization, MFA, tenant isolation or ongoing abuse monitoring. API secrets and webhook signing secrets belong in a secret manager; never store plaintext credentials in these rows.
- Campaign quote and budget cap are references/limits, not ledger balances. WS15 owns reservations, holds, charges, releases, refunds and postings. Store WS15 transaction/event references separately with uniqueness/idempotency constraints when the settlement contract is finalized.
- Campaign task rows must reference the originating campaign through a trusted relation (for example, a campaign-task association table or a nullable campaign ID with a strict FK). Enforce tenant ownership and task membership in service/transaction logic; do not trust tenant IDs supplied in payloads.
- The outbox row is committed in the same transaction as the domain event/result state transition. A dispatcher signs and delivers it asynchronously. Retries retain the same event_id; clients deduplicate. Keep delivery attempts/errors in a separate append-only attempt log if operational/audit requirements demand it.
- Webhook URLs and headers are tenant-controlled untrusted input. Validate destinations and enforce SSRF-safe egress at delivery time, including DNS rebinding/redirect defenses. Never log signing secrets or full sensitive payloads.
- Store only the minimum customer-visible result in the webhook payload. Do not include worker IDs, device Trust Scores, raw IP/precise location, fraud rules, protected validation material or other tenants' data.
- Dashboard counts and throughput should be derived from auditable task/campaign events with explicit denominators and time windows. Do not treat a webhook delivery state as the authoritative task completion state.
- The example API and webhook remain illustrative. Final OpenAPI/JSON Schema contracts, event ordering semantics, retention, signature algorithm and retry schedule require separate versioned decisions.
