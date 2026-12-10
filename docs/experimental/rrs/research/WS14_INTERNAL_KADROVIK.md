> **FROZEN — OUT OF ACTIVE SCOPE UNTIL GLAFIRA v1.0.** Preserved research only; not an active implementation plan. See [Experimental RRS archive](../README.md) and [ADR-0006](../../../architecture/adr/0006-consolidated-owner-decisions-and-v1-scope.md).

> **OUT OF SCOPE v0.x — RESEARCH BACKLOG.** Preserved, not deleted. Re-entry requires an owner-approved ADR and a STATUS.md update.

# WS14 Internal Kadrovik — Distributed Workforce

**Status: research backlog only — outside scope v0.x.** No implementation or commercial launch is authorized by this document.

## 1. Product boundary

Internal Kadrovik is a trusted control-plane service for coordinating opted-in GLAFIRA network nodes: phones, desktops, and self-hosted/VPS workers. It is not the external OSINT product and must not receive its person-search dossiers or customer report contents by default.

The service discovers eligible worker capabilities, assigns bounded tasks, verifies results, manages node reputation, and emits auditable reward events to WS15.

## 2. Core capabilities

### Node identity and enrollment
- Explicit owner-controlled enrollment, device identity, key rotation, revocation and session expiry.
- Separate user, device, worker-agent and task identities.
- Device ownership and operator consent must be established before work is offered.
- Re-enrollment and duplicate identities must not silently inherit reputation.

### Capability and resource profile
- Declare supported task types, OS/architecture, CPU/GPU/RAM, available storage, network class and software versions.
- Use short-lived, privacy-minimized capability reports; avoid collecting unrelated device telemetry.
- Capability claims are not proof of performance or integrity. Benchmark tasks and observed outcomes supplement self-reported data.
- Worker selection must respect user-defined CPU/GPU, memory, network, battery, storage, thermal and quiet-hour budgets.

### Skill-based task routing
- Match tasks to explicit capability requirements, reliability, latency, cost and current resource budget.
- Tasks are signed, scoped, time-limited, idempotent where possible, and carry input/output schemas and maximum resource limits.
- Workers receive only the minimum data needed for a task.
- Offer/accept/decline, pause, cancel, timeout, retry and result-submission states must be explicit.
- No silent remote command execution, unrestricted filesystem access, or arbitrary code execution on personal devices.

### Result validation and anti-fraud
- Validate schema, signatures, provenance, task completion and deterministic checks where available.
- Use redundant execution or independent verification for high-impact outputs.
- Controlled challenge/benchmark tasks may detect faulty or fabricated results, but must not deceive users into unsafe actions or collect unrelated private data.
- Detect Sybil patterns, collusion, replay, duplicate submissions, emulator farms and fabricated capability claims using proportionate signals.
- No single heuristic or hidden score should trigger irreversible exclusion or confiscation.

### Reputation and progression
- Maintain an explainable, versioned Trust Score with evidence, confidence, decay/recency and task-class context.
- Separate reliability, capability, security and policy-compliance dimensions instead of collapsing all behavior into one opaque number.
- New nodes start with limited task scope and earn access through verified performance.
- Proposed progression labels (Trainee → Specialist → Expert) are illustrative and require owner approval.
- Provide reason codes, notice, appeal, human review for severe sanctions, and a correction path for mistaken fraud flags.
- Do not use protected traits or unrelated personal behavior in reputation.


## 2A. Dynamic Trust Score — proposed initial model

The following values preserve the owner's submitted starting point for controlled experiments. They are provisional calibration parameters, not an approved production policy. Store each score change as an auditable event with reason code, evidence reference, policy version, timestamp, confidence and appeal status.

### Score range and initial value

- Normalize the node's operational Trust Score to 0–100.
- Proposed enrollment baseline: 50/100, subject to identity/enrollment checks. It is a probationary starting point, not proof of trust.
- The score is calculated server-side from verified evidence. A worker heartbeat must never submit an authoritative current_trust_score.
- Use separate dimensions (task reliability, result integrity, operational stability, and policy/security risk) and derive a bounded overall score. Keep dimensions visible to authorized operators; do not let a single opaque aggregate hide why a decision was made.
- Apply bounded contributions, recency/decay, confidence weighting and anti-farming limits. Define minimum evidence and sample sizes before granting high-trust privileges. Do not allow unlimited uptime or repeated trivial tasks to farm the score.

### Candidate score events

| Submitted rule | Proposed handling |
|---|---|
| +2 for a task passing cross-validation | Candidate positive event only after independent verification; cap contribution by task class and time window |
| +5 for seven days of background uptime | Replace uninterrupted background work with a capped reliability bonus for eligible, consented availability windows; do not penalize OS power management or user pauses |
| +10 for 4G/5G | Do not add trust points for mobile IP/network type. Record network class as a task-routing capability/suitability attribute only; never infer B2B trust or identity from an IP class |
| +1 per stable uptime hour | Replace uncapped hourly accrual with a small capped stability signal over a rolling window; uptime alone cannot raise a node to Elite |
| −15 for a failed honey/control task | Candidate risk event only after validating task clarity, ground truth, delivery integrity and repeatability; one miss triggers review/reduced task scope, not automatic guilt |
| −5 for sudden IP/location change | No automatic score penalty. IP changes and location estimates are noisy, privacy-sensitive and common on mobile networks; use narrowly scoped anomaly signals only where lawful and necessary |
| −10 for emulator/root detection | Treat as an environment/capability signal, not proof of fraud. Many legitimate users run rooted or emulated environments; exclude the node only from task classes whose threat model requires stronger device integrity |
| −20 for implausibly fast/repeated identical answers | Candidate anomaly signal. Compare against task complexity, network latency, client version and population distributions; require corroborating evidence before sanctions |

The numeric weights must be evaluated using labeled benign/adversarial test data, false-positive/false-negative rates, and simulation of farming and collusion. Never silently rewrite historical score events when the formula changes; version the policy and record recalculation provenance.

### Proposed access bands

| Score | Proposed band | Permitted treatment |
|---|---|---|
| 0–39 | Quarantine / restricted verification | Pause high-value work; allow only safe, low-risk calibration or appeal/recovery tasks. Never assign meaningless or deceptive work as punishment |
| 40–69 | Standard | Eligible for basic tasks whose requirements are met |
| 70–89 | Trusted | Eligible for higher-value tasks subject to capability, verification and resource constraints |
| 90–100 | Elite | May be eligible for high-assurance tasks and supervised validator duties after additional qualification |

Thresholds are policy configuration, not hard-coded assumptions. A band never overrides task-specific capability, consent, legal restrictions or local resource limits. Quarantine must have a reason, review path, time limit/reassessment policy and appeal process.

## 2B. Skill-Based Routing — task and node matching

Use structured, typed capability fields and task requirements rather than a single opaque hardware_specs >= task_requirements comparison. The SQL below is illustrative only; production matching must validate each capability dimension, current resource budget, freshness and policy.

| Task class | Example eligibility constraints | Candidate node class |
|---|---|---|
| Website availability probe | User-authorized target; suitable network path; low CPU/RAM; Trust Score ≥40; explicit network-use consent | Opted-in phones or desktops |
| Image annotation | Supported display/input; stable connection; adequate CPU/RAM; Trust Score ≥60 | Tablets and desktops, or an explicitly suitable device |
| Local model inference | Compatible GPU/runtime; available VRAM/RAM; model/license permission; thermal/power budget; Trust Score ≥75 | Capable workstations and gaming PCs |
| Heavy parsing/compute | Approved workload; adequate RAM/CPU; stable availability; data-center/owner-operated server profile where required; Trust Score ≥85 | Opted-in VPS and servers |

Routing must also consider data sensitivity, geographic/jurisdictional constraints, workload deadlines, price, expected reliability, fairness/load distribution and task duplication requirements. A network class or IP reputation is not a substitute for node identity or trust.

Illustrative query shape (not executable production SQL):

~~~sql
SELECT node_id
FROM eligible_nodes
WHERE capability_match(node_capabilities, task_requirements)
  AND trust_score >= :minimum_trust
  AND consent_allows(:task_class)
  AND resource_budget_available(:task_resources)
  AND capability_report_is_fresh(:now)
ORDER BY policy_rank DESC
LIMIT :candidate_count;
~~~

The matching functions above represent policy/typed matching logic, not built-in SQL operators. Avoid selecting workers solely by descending Trust Score; use a policy-defined ranking that balances fit, quality, load, cost and fairness.

## 2C. Honey Pots, control tasks and anti-fraud

Control tasks are quality-measurement instruments, not a license for arbitrary deception or automatic punishment.

### Control-task types

1. Known-answer controls: reviewed image/text examples with unambiguous ground truth, versioned datasets and known annotation ambiguity.
2. No-answer / impossible-condition controls: tasks whose correct result is explicitly not present or not found; verify that the prompt and input genuinely support that answer.
3. Behavioral anomaly detection: response-time distributions, repeated payloads, duplicate patterns, replay signatures and cross-task consistency, evaluated against task class and network/client latency.
4. Cross-validation: independent workers or trusted adjudicators review selected results; avoid correlated validators and collusion rings.

### Sampling and sanctions

- The submitted 10–15% control-task ratio is a candidate test range, not a universal production constant. Tune per task class, risk, cost, statistical power and user experience; disclose in the applicable participation terms that quality checks occur.
- Keep control tasks representative and safe. Do not collect unrelated personal information, induce unsafe behavior or use controls to trick users into granting permissions.
- A single wrong answer, a fast answer, a repeated answer or an IP change does not automatically zero a score or freeze an account.
- Combine independent signals, preserve evidence, estimate confidence, allow re-test and human review for material sanctions, and provide a reasoned appeal.
- Duplicate hardware/device identifiers are risk signals only. Do not assume a stable, globally unique hardware ID is available or lawful to collect. Prefer privacy-preserving app-generated enrollment credentials, attestation where supported, rate limits and Sybil-resistant controls.
- Distinguish accidental quality failures, unsupported environments, compromised clients and deliberate fraud. Apply proportionate, reversible restrictions.

## 2D. XP and career progression

XP tracks accumulated participation/experience; Trust Score tracks current reliability. They are separate ledgers and must not be conflated.

| Proposed career tier | XP range | Candidate privileges / gates |
|---|---:|---|
| Trainee | 0–499 XP | Basic, low-risk tasks; training and calibration |
| Specialist | 500–1,999 XP | Broader task classes after Trust Score and capability gates; referral privileges only if separately approved |
| Expert / Validator | 2,000+ XP | Eligible for advanced tasks and validator qualification; requires current Trust Score, task-specific accuracy and conflict-of-interest checks |

The proposed progression goals (Trust Score ≥60 for Specialist and ≥80 for Expert) are candidate gates, not automatic promotions. XP awards must be tied to verified work, bounded by task class and protected against duplicate/replay farming. Multipliers (including the proposed 1.2×) are economic policy owned by WS15 and require unit-economics approval.

### Expert validation rewards

- Validators must be selected by qualification and independence, not XP alone.
- Use multiple independent validators or an adjudicator for disputed/high-impact results.
- A validator may optionally place a refundable stake/hold if WS15 later supports it; do not burn tokens or make payment a substitute for qualification.
- Release the hold and award a bounded bonus only after the validation outcome is independently confirmed. Penalize collusion only with evidence and appeal.
- Prevent reciprocal rings, self-validation, referral conflicts and repeated pairing. Track validator precision and calibration over time.
- The final reward is an idempotent WS15 settlement event; WS14 never updates a token balance directly.

## 2E. Heartbeat and worker protocol — illustrative flow

The submitted five-minute heartbeat interval and FastAPI/PostgreSQL stack are hypotheses for a prototype, not approved requirements or technology selections.

### Minimal heartbeat

An opted-in worker may periodically report only what is needed for routing and health:
- enrollment-scoped node identifier and authenticated session/sequence;
- agent version and coarse OS/architecture capability;
- task-relevant resource availability (coarse CPU/RAM/GPU budget), subject to user consent;
- network class/quality where needed for a specific task;
- local resource policy state (paused/available/limited) and heartbeat timestamp.

Do not send a user-supplied Trust Score. Avoid continuous precise location, raw IP history, installed-app inventories, hardware serials, personal files, or unrelated telemetry. Network transport necessarily exposes connection metadata to infrastructure; retention and access must be minimized and documented.

Heartbeat cadence should be adaptive/configurable by platform and task state, with backoff during idle/offline periods. Mobile clients must respect OS background-execution limits and user battery/data settings. A five-minute interval must be tested for battery, data, thermal impact and platform feasibility; iOS cannot promise uninterrupted background execution.

### Task lifecycle

1. Agent authenticates and sends a signed heartbeat/capability update.
2. Gateway validates identity, freshness, sequence and local policy; registry stores the minimum required state.
3. Scheduler matches an eligible task against typed capabilities, Trust Score band, consent, resource budget and task policy.
4. Agent receives a signed task manifest with task ID, type, bounded payload/reference, input/output schema, expiry, resource limits and required permissions.
5. Agent explicitly accepts or declines; local worker rechecks policy before execution and can pause/cancel.
6. Result is returned with task ID, manifest version, output, execution metadata and integrity proof; no unnecessary device telemetry is attached.
7. Verification service performs deterministic checks, control-task checks or independent cross-validation.
8. Reputation service appends Trust Score/XP events with evidence and policy version.
9. On verified completion, WS14 emits an authenticated idempotent reward event to WS15. WS15 alone records the financial posting and resulting balance.

Never send arbitrary executable code or an unrestricted command in a task payload. Prefer declarative task types and typed, size-limited data references. The worker must be sandboxed and enforce local consent/resource policy independently of the server.

### Illustrative stack candidates

FastAPI and PostgreSQL may be evaluated for a prototype, but remain unselected. Compare operational cost, security maturity, mobile-agent protocol support, queue semantics, migrations, observability, backup/restore, offline behavior and scaling before recording an ADR. The SQL sketch and JSON examples are explanatory, not approved API/schema contracts.

## 2F. Updated acceptance gates for these modules

- Trust Score event ledger, versioning, bounded contribution/decay, anti-farming simulations and reproducible score calculation.
- False-positive/false-negative evaluation for each anti-fraud signal; no automatic irreversible sanction from one signal.
- Band transition, quarantine reassessment, appeal and human-review tests.
- Routing conformance tests against device/task capability matrices and stale/missing telemetry.
- Control-task ground-truth review, sampling-rate experiments and validator independence/collusion tests.
- XP/Trust Score separation, tier qualification, promotion/demotion and reward idempotency tests.
- Heartbeat privacy review and battery/data/thermal tests on supported Android/iOS/desktop profiles.
- Signed manifest, replay protection, sandbox, cancellation, local resource enforcement and payload minimization tests.
- WS15 settlement integration tests; no direct balance mutation in WS14.

## 3. Security and user control

- Participation is opt-in and revocable. The user can pause work, cap resources, inspect task categories, and remove the node.
- Enforce least privilege, sandboxing, signed task manifests, secure transport, replay protection, output validation and audit trails.
- Separate control-plane commands from worker execution; the worker must independently enforce local policy.
- Never use a user's device for OSINT collection, person profiling, credential discovery, or sensitive-data processing by default. Such workloads require a separate explicit legal, safety and consent review and must not be smuggled into generic compute tasks.
- Protect against malicious task payloads, prompt injection, poisoned inputs, data exfiltration, dependency compromise and malicious coordinators.
- Reputation and payment records must be tamper-evident; do not expose private device telemetry to other participants.

## 4. Logical service boundaries

1. Node identity/enrollment and trust registry.
2. Capability and resource registry.
3. Task catalogue and policy gate.
4. Scheduler/skill-based router.
5. Worker protocol and task lifecycle.
6. Result validation and independent verification.
7. Fraud/risk signal engine and appeal workflow.
8. Reputation/progression service.
9. Audit/observability and operator console.
10. Reward-event publisher to WS15.

The orchestrator publishes signed, idempotent reward events. It does not directly edit user balances or define token supply.

## 5. Reward integrity

- Reward only after a task reaches a defined verified state.
- Distinguish offered, accepted, completed, verified, disputed, rewarded, reversed and expired states.
- Prevent duplicate rewards through idempotency keys and unique task/settlement references.
- Make clawbacks, disputes and reversals explicit ledger transactions; never silently rewrite history.
- Reward policy, task pricing and issuance limits belong to WS15 and require owner approval.

## 6. Acceptance evidence before implementation

- Threat model including Sybil, collusion, replay, fake benchmarks, compromised worker, malicious coordinator and denial-of-service.
- Worker consent, pause/revoke and local resource-budget tests.
- Task sandbox and data-minimization review.
- Measured routing quality and resource impact across minimum phones, desktops and VPS profiles.
- Result-verification false-accept/false-reject evaluation.
- Trust-score explainability, appeal and anti-discrimination review.
- Exactly-once economic settlement tests through WS15.
- Explicit owner decision recorded in ADRs.

## 7. Data model and persistence boundary

The consolidated provisional relational model for users, enrolled devices, tasks, assignment attempts, independent verification and the WS15 settlement boundary is documented in [WS14–WS15 Data Model and PostgreSQL Schema Proposal](WS14_WS15_DATABASE_SCHEMA.md). It incorporates the owner's table sketches with privacy, lifecycle, audit and idempotency safeguards. PostgreSQL remains an evaluation candidate only. WS14 owns task/reputation events and publishes verified reward events; WS15 alone owns accounts, postings and balances. Do not implement direct balance mutation, worker-visible answer keys or destructive cascades for audit/financial history.


## 2G. Cross-validation and consensus policy (proposal)

Cross-validation uses risk-tiered verification, not a universal majority rule. The candidate modes are majority voting for suitable low-ambiguity tasks, calibrated weighted voting for selected higher-impact tasks, and qualified expert/human adjudication for unresolved or high-impact cases. Thresholds, participant counts, task coverage and reward amounts remain experiments until approved and measured.

- **Majority mode:** independent assignments may be compared using a task-specific normalization/equivalence rule. A 2-of-3 match can resolve a round only when the task is sufficiently deterministic, validators are independent and the policy's calibrated acceptance threshold is met. Majority count alone does not prove a particular accuracy percentage.
- **Weighted mode:** weights may consider validated task-class calibration, uncertainty, evidence quality and a bounded Trust Score contribution. Trust Score must not be the sole weight or allow a high-score minority to overrule reliable evidence automatically. Store the weight and score snapshot used for each vote, plus policy version.
- **Expert mode:** qualified Specialists/Experts may review disputed or high-impact outputs. Qualification requires task-specific measured accuracy, current evidence, conflict checks and independence; XP or Trust Score alone is insufficient. Escalate unresolved cases to a human moderator or a separately validated adjudication process.
- **Ambiguous outcomes:** preserve the round as AMBIGUOUS or REVIEW_REQUIRED; do not fabricate a winner. A later expert/human decision is linked to the earlier round and its evidence.
- **Anomaly handling:** response speed, repeated answers and outlier status are signals for corroboration, not automatic rejection, score deductions or proof of collusion.
- **Task quality:** disagreement triggers inspection of prompt clarity, schema, source-data quality and ambiguity. Do not automatically lower difficulty or let an LLM rewrite production tasks without a versioned review/validation gate.
- **Rewards:** pay for good-faith participation according to an owner-approved WS15 policy. Consensus bonuses and expert holds are optional proposals; any hold, release, forfeiture, bonus or reversal is an idempotent WS15 ledger event. An outlier is not automatically unpaid or penalized.
- **Evidence:** persist consensus rounds and individual votes, policy version, participant set, normalized answer/digest, confidence, status, timestamps and adjudication provenance. See the relational proposal in [WS14_WS15_DATABASE_SCHEMA.md](WS14_WS15_DATABASE_SCHEMA.md).

Claims such as “2 of 3 means over 95% accuracy,” “5–10x B2B quality,” or moderator-free expert arbitration are not established. Validate each task class against representative ground truth, correlated-error and collusion scenarios, false-accept/false-reject rates, calibration and cost before making service guarantees.


## 2H. B2B campaign execution boundary

B2B campaigns are customer-owned requests routed through a separate WS16 tenant/API and campaign layer. WS14 receives only validated, policy-approved task manifests and the minimum task payload needed for execution. WS14 retains authority over worker consent, capability matching, resource limits, validation, anti-fraud, appeals and reward-event emission. A customer priority flag cannot override these gates or bypass fairness/capacity policy.

WS14 exposes only verified, policy-approved result events and minimum settlement references to WS16. It must not expose worker identity, device Trust Score, raw IP, precise location, private telemetry, honey-pot ground truth or internal fraud heuristics to customers. WS16 handles tenant-facing dashboards, export and webhooks; WS15 alone handles customer charges, held funds, worker rewards, refunds and reversals. See [WS16 B2B Campaign Platform](../products/KADROVIK_B2B_CAMPAIGNS.md).



## Owner requirements: Internal Kadrovik scope

Internal Kadrovik explicitly covers trust score/reputation, device routing, honeypot results, task assignment and anti-fraud. It remains a WS14 internal workforce control plane and does not become External Kadrovik/OSINT. It emits evidence-backed eligibility and reward events; WS04 owns durable task lifecycle, WS06 owns identity/authorization, and WS15 alone posts ledger entries.

Trust score is not a single opaque or irreversible punishment value. Persist provenance, evidence class, confidence/calibration, freshness, policy version, reviewer/adjudication, appeal state and outcome. Separate capability/reliability/reputation dimensions where useful; prevent a single honeypot failure or anomalous answer from silently causing irreversible forfeiture. Include false-positive monitoring, Sybil/collusion tests, score decay/freshness and human review for consequential sanctions. Device routing considers opt-in, capabilities, live resource budget, reliability and task policy; never route based only on an unverified self-report.
